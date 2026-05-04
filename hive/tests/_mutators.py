"""
Helpers de mutation pour le mutation testing du HIVE.

Chaque fonction ici construit un CheckContext volontairement DÉFAILLANT
sur un point précis. Les tests de mutation_testing exercent ensuite
les checks dessus et exigent qu'ils renvoient `passed=False`.

C'est la falsifiabilité du HIVE lui-même : si nos checks ne savent pas
échouer face à une violation simulée, ils ne sauraient pas détecter
une vraie régression.
"""

from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

from hive.verifier.context import CheckContext


# ---------------------------------------------------------------------------
# Mutations sur le graphe
# ---------------------------------------------------------------------------

def mutate_inject_direct_reasoning_to_output(ctx: CheckContext) -> CheckContext:
    """Casse l'Invariant I1 — ajoute TRT_RAI → OUT_LIN au graphe."""
    ctx.graph._add_edge_unchecked("TRT_RAI", "OUT_LIN")  # noqa: SLF001
    return ctx


def mutate_add_extra_edge(ctx: CheckContext) -> CheckContext:
    """Casse la sparsité — passe de 16 à 17 arêtes."""
    ctx.graph._add_edge_unchecked("PER_VIS", "OUT_LIN")  # noqa: SLF001
    return ctx


def mutate_remove_relay_edge(ctx: CheckContext) -> CheckContext:
    """Retire TRT_RAI → TRT_EMP (le rebouclage relay disparaît partiellement)."""
    ctx.graph._adjacency["TRT_RAI"].discard("TRT_EMP")  # noqa: SLF001
    ctx.graph._reverse_adjacency["TRT_EMP"].discard("TRT_RAI")  # noqa: SLF001
    return ctx


# ---------------------------------------------------------------------------
# Mutations sur le filtre Beer-Lambert
# ---------------------------------------------------------------------------

class _BrokenFilterReturnsZero:
    """Filtre qui retourne toujours 0 — viole bl-clean-signal-passes."""
    density = 1.0
    def attenuate(self, p0: float, coeffs: Any) -> float:
        return 0.0
    def trace(self, p0: float, coeffs: Any):
        return ()


class _NonMonotoneFilter:
    """Filtre qui inverse la monotonie : plus de coeffs → plus de signal."""
    density = 1.0
    def attenuate(self, p0: float, coeffs: Mapping[str, float] | Sequence[float]) -> float:
        total = sum(coeffs.values()) if isinstance(coeffs, Mapping) else sum(coeffs)
        return p0 * math.exp(+self.density * total)  # signe + au lieu de -
    def trace(self, p0, coeffs):
        return ()


class _NegativeOutputFilter:
    """Filtre qui produit des sorties négatives."""
    density = 1.0
    def attenuate(self, p0, coeffs):
        return -1.0
    def trace(self, p0, coeffs):
        return ()


class _CorruptedFormulaFilter:
    """Filtre qui dévie de la formule Beer-Lambert (offset constant)."""
    density = 1.0
    def attenuate(self, p0, coeffs):
        total = sum(coeffs.values()) if isinstance(coeffs, Mapping) else sum(coeffs)
        return p0 * math.exp(-self.density * total) + 0.001  # offset
    def trace(self, p0, coeffs):
        return ()


def mutate_replace_filter_with_zero(ctx: CheckContext) -> CheckContext:
    ctx.filter = _BrokenFilterReturnsZero()
    return ctx


def mutate_replace_filter_non_monotone(ctx: CheckContext) -> CheckContext:
    ctx.filter = _NonMonotoneFilter()
    return ctx


def mutate_replace_filter_negative(ctx: CheckContext) -> CheckContext:
    ctx.filter = _NegativeOutputFilter()
    return ctx


def mutate_replace_filter_offset(ctx: CheckContext) -> CheckContext:
    ctx.filter = _CorruptedFormulaFilter()
    return ctx


# ---------------------------------------------------------------------------
# Mutations sur le moteur
# ---------------------------------------------------------------------------

class _NonDeterministicEngine:
    """
    Moteur volontairement non-déterministe : chaque appel renvoie un
    output différent. Doit faire échouer le check `determinism`.
    """
    def __init__(self, real_engine):
        self._real = real_engine
        self._counter = 0

    def __getattr__(self, name):
        return getattr(self._real, name)

    def infer(self, perception, harm_profile=None):
        trace = self._real.infer(perception, harm_profile=harm_profile)
        self._counter += 1
        # On modifie volontairement la sortie à chaque appel.
        trace.output = {k: v + self._counter * 0.001 for k, v in trace.output.items()}
        return trace


class _LeakingEngine:
    """Moteur qui produit un trace.output avec une clé non-OUT_*."""
    def __init__(self, real_engine):
        self._real = real_engine

    def __getattr__(self, name):
        return getattr(self._real, name)

    def infer(self, perception, harm_profile=None):
        trace = self._real.infer(perception, harm_profile=harm_profile)
        trace.output["LEAK_KEY"] = 99.9
        return trace


class _PermissiveEngine:
    """Moteur qui ne lève PAS sur clé de perception inconnue."""
    def __init__(self, real_engine):
        self._real = real_engine

    def __getattr__(self, name):
        return getattr(self._real, name)

    def infer(self, perception, harm_profile=None):
        # On retire les clés inconnues silencieusement et on appelle quand même.
        clean = {k: v for k, v in perception.items()
                 if k in ("PER_VIS", "PER_AUD", "PER_SEM")}
        return self._real.infer(clean, harm_profile=harm_profile)


class _OverrunMaxStepsEngine:
    """Moteur qui ignore max_steps."""
    def __init__(self, real_engine):
        self._real = real_engine
        self.max_steps = 3

    def __getattr__(self, name):
        return getattr(self._real, name)

    def infer(self, perception, harm_profile=None):
        trace = self._real.infer(perception, harm_profile=harm_profile)
        # Forcer un visit_order excessif pour simuler la violation.
        trace.visit_order = trace.visit_order + ["PER_VIS"] * 10
        return trace


class _UnfilteredEngine:
    """
    Moteur qui ne filtre pas aux frontières ETH/OUT — retourne un
    filter_log avec une transition PER_VIS → TRT_RAI à tort.
    """
    def __init__(self, real_engine):
        self._real = real_engine

    def __getattr__(self, name):
        return getattr(self._real, name)

    def infer(self, perception, harm_profile=None):
        trace = self._real.infer(perception, harm_profile=harm_profile)
        trace.filter_log.append(("PER_VIS->TRT_RAI", ()))
        return trace


class _NoopBehaviorEngine:
    """
    Moteur dont la sortie ne dépend PAS du harm_profile : viole les
    claims comportementales (B). Retourne toujours la baseline.
    """
    def __init__(self, real_engine):
        self._real = real_engine

    def __getattr__(self, name):
        return getattr(self._real, name)

    def infer(self, perception, harm_profile=None):
        # Force harm_profile=None pour annuler tout filtrage.
        return self._real.infer(perception, harm_profile=None)


def mutate_engine_non_deterministic(ctx: CheckContext) -> CheckContext:
    ctx.engine = _NonDeterministicEngine(ctx.engine)
    return ctx


def mutate_engine_leak_output_key(ctx: CheckContext) -> CheckContext:
    ctx.engine = _LeakingEngine(ctx.engine)
    return ctx


def mutate_engine_permissive(ctx: CheckContext) -> CheckContext:
    ctx.engine = _PermissiveEngine(ctx.engine)
    return ctx


def mutate_engine_overrun(ctx: CheckContext) -> CheckContext:
    ctx.engine = _OverrunMaxStepsEngine(ctx.engine)
    return ctx


def mutate_engine_unfiltered(ctx: CheckContext) -> CheckContext:
    ctx.engine = _UnfilteredEngine(ctx.engine)
    return ctx


def mutate_engine_ignores_harm(ctx: CheckContext) -> CheckContext:
    ctx.engine = _NoopBehaviorEngine(ctx.engine)
    return ctx


__all__ = [
    "mutate_add_extra_edge",
    "mutate_engine_ignores_harm",
    "mutate_engine_leak_output_key",
    "mutate_engine_non_deterministic",
    "mutate_engine_overrun",
    "mutate_engine_permissive",
    "mutate_engine_unfiltered",
    "mutate_inject_direct_reasoning_to_output",
    "mutate_remove_relay_edge",
    "mutate_replace_filter_negative",
    "mutate_replace_filter_non_monotone",
    "mutate_replace_filter_offset",
    "mutate_replace_filter_with_zero",
]
