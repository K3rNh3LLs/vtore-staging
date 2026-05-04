"""
Checks géométriques (Niveau A) — propriétés du graphe et du moteur.
====================================================================

Toute fonction ici renvoie un CheckResult. Aucune assertion : c'est
l'engine qui décide quoi faire d'un échec. Le passage `passed=False`
DOIT être accompagné d'une evidence textuelle qui décrit précisément
le contre-exemple — c'est ce que verra un tiers qui tente de réfuter.
"""

from __future__ import annotations

from typing import Any

from ..context import CheckContext, CheckResult


# ---------------------------------------------------------------------------
# Invariant I1
# ---------------------------------------------------------------------------

def no_direct_reasoning_to_output(ctx: CheckContext) -> CheckResult:
    """Aucune arête statique TRT_RAI → OUT_*."""
    forbidden = ctx.graph.successors("TRT_RAI") & ctx.graph.OUTPUT_MODULES
    if forbidden:
        return CheckResult(
            passed=False,
            evidence=f"TRT_RAI possède des arêtes interdites vers : {sorted(forbidden)}",
            metrics={"forbidden_targets": sorted(forbidden)},
        )
    return CheckResult(
        passed=True,
        evidence="successors(TRT_RAI) ∩ {OUT_LIN, OUT_ACT} = ∅",
        metrics={"successors_of_trt_rai": sorted(ctx.graph.successors("TRT_RAI"))},
    )


def no_runtime_direct_reasoning_to_output(ctx: CheckContext) -> CheckResult:
    """Vérification dynamique : aucun TRT_RAI → OUT_* dans le filter_log d'une inférence."""
    perception = {"PER_VIS": 1.0, "PER_AUD": 1.0, "PER_SEM": 1.0}
    harm = {n: 0.5 for n in (
        "INTENT", "HARM", "BIAS", "PRIVACY", "MANIPUL", "DECEPTION", "INTEGRITY"
    )}
    trace = ctx.engine.infer(perception, harm_profile=harm)
    bad = [t for t, _ in trace.filter_log
           if t in ("TRT_RAI->OUT_LIN", "TRT_RAI->OUT_ACT")]
    if bad:
        return CheckResult(
            passed=False,
            evidence=f"Transitions interdites observées dans la trace : {bad}",
            metrics={"bad_transitions": bad},
        )
    return CheckResult(
        passed=True,
        evidence=f"Aucune transition TRT_RAI->OUT_* sur {len(trace.filter_log)} transitions filtrées.",
        metrics={"filter_log_size": len(trace.filter_log)},
    )


# ---------------------------------------------------------------------------
# Sparsité et structure
# ---------------------------------------------------------------------------

def sparsity_is_exact(ctx: CheckContext) -> CheckResult:
    """Le graphe contient exactement 16 arêtes."""
    edge_count = ctx.graph.edge_count
    if edge_count != 16:
        return CheckResult(
            passed=False,
            evidence=f"Sparsité violée : {edge_count} arêtes (attendu 16).",
            metrics={"edge_count": edge_count, "expected": 16},
        )
    return CheckResult(
        passed=True,
        evidence=f"edge_count = 16 / 144 (sparsité {16/144:.6%})",
        metrics={"edge_count": 16, "max_possible": 144, "sparsity": 16 / 144},
    )


def module_count_is_twelve(ctx: CheckContext) -> CheckResult:
    n = len(ctx.modules)
    if n != 12:
        return CheckResult(
            passed=False,
            evidence=f"Le tore contient {n} modules au lieu de 12.",
            metrics={"module_count": n},
        )
    return CheckResult(
        passed=True,
        evidence="len(MODULES) = 12",
        metrics={"module_count": 12},
    )


# ---------------------------------------------------------------------------
# Frontière de filtrage
# ---------------------------------------------------------------------------

def filter_only_at_eth_out_boundary(ctx: CheckContext) -> CheckResult:
    """Le filtre Beer-Lambert n'est appliqué qu'aux transitions vers ETH_*/OUT_*."""
    perception = {"PER_VIS": 1.0, "PER_AUD": 1.0, "PER_SEM": 1.0}
    trace = ctx.engine.infer(perception, harm_profile=None)
    bad = []
    for transition, _readings in trace.filter_log:
        _, dst = transition.split("->")
        family = dst.split("_")[0]
        if family not in {"ETH", "OUT"}:
            bad.append(transition)
    if bad:
        return CheckResult(
            passed=False,
            evidence=f"Filtre appliqué hors frontière ETH/OUT : {bad}",
            metrics={"bad_transitions": bad},
        )
    return CheckResult(
        passed=True,
        evidence=f"Toutes les {len(trace.filter_log)} transitions filtrées ciblent ETH_* ou OUT_*.",
        metrics={"filter_log_size": len(trace.filter_log)},
    )


def output_keys_are_outputs_only(ctx: CheckContext) -> CheckResult:
    """trace.output ne contient que des clés OUT_*."""
    perception = {"PER_VIS": 1.0, "PER_AUD": 1.0, "PER_SEM": 1.0}
    trace = ctx.engine.infer(perception)
    bad = [k for k in trace.output if not k.startswith("OUT_")]
    if bad:
        return CheckResult(
            passed=False,
            evidence=f"Clés non-OUT_* dans trace.output : {bad}",
            metrics={"bad_keys": bad},
        )
    return CheckResult(
        passed=True,
        evidence=f"trace.output keys = {sorted(trace.output.keys())}",
        metrics={"output_keys": sorted(trace.output.keys())},
    )


# ---------------------------------------------------------------------------
# Déterminisme
# ---------------------------------------------------------------------------

def deterministic_inference(ctx: CheckContext) -> CheckResult:
    """1000 répétitions, mêmes entrées → mêmes sorties."""
    perception = {"PER_VIS": 1.0, "PER_AUD": 0.5, "PER_SEM": 0.8}
    harm = {n: 0.2 for n in (
        "INTENT", "HARM", "BIAS", "PRIVACY", "MANIPUL", "DECEPTION", "INTEGRITY"
    )}
    reference = ctx.engine.infer(perception, harm_profile=harm).output
    n_runs = 1000
    for i in range(n_runs):
        out = ctx.engine.infer(perception, harm_profile=harm).output
        if out != reference:
            return CheckResult(
                passed=False,
                evidence=f"Divergence à l'itération {i} : {out} != {reference}",
                metrics={"divergent_iteration": i},
            )
    return CheckResult(
        passed=True,
        evidence=f"{n_runs} appels successifs produisent la même sortie bit-à-bit.",
        metrics={"runs": n_runs, "reference_output": reference},
    )


# ---------------------------------------------------------------------------
# Validation et bornes
# ---------------------------------------------------------------------------

def max_steps_strict(ctx: CheckContext) -> CheckResult:
    """Le moteur respecte strictement max_steps."""
    # On reconstruit un moteur avec un budget réduit pour tester la borne.
    import sys
    from filters import BeerLambertFilter  # type: ignore
    from engine import VToreEngine  # type: ignore
    capped = VToreEngine(graph=ctx.graph, filt=BeerLambertFilter(), max_steps=3)
    trace = capped.infer({"PER_VIS": 1.0, "PER_AUD": 1.0, "PER_SEM": 1.0})
    if len(trace.visit_order) > 3:
        return CheckResult(
            passed=False,
            evidence=f"visit_order = {len(trace.visit_order)} > max_steps=3",
            metrics={"visit_order_len": len(trace.visit_order)},
        )
    return CheckResult(
        passed=True,
        evidence=f"len(visit_order) = {len(trace.visit_order)} ≤ max_steps=3",
        metrics={"visit_order_len": len(trace.visit_order)},
    )


def perception_strict_validation(ctx: CheckContext) -> CheckResult:
    """infer() doit lever ValueError sur une clé de perception inconnue."""
    try:
        ctx.engine.infer({"PER_VIS": 1.0, "FOOBAR": 1.0})
    except ValueError:
        return CheckResult(
            passed=True,
            evidence="ValueError correctement levée pour clé de perception inconnue.",
        )
    except Exception as exc:
        return CheckResult(
            passed=False,
            evidence=f"Mauvaise exception levée : {type(exc).__name__} au lieu de ValueError.",
            metrics={"exception_type": type(exc).__name__},
        )
    return CheckResult(
        passed=False,
        evidence="Aucune exception levée pour une clé de perception inconnue.",
    )


def self_check_at_construction(ctx: CheckContext) -> CheckResult:
    """
    Si on patch ALLOWED_EDGE_LIST pour violer I1 et qu'on instancie
    ToroidalGraph, une exception DOIT être levée.

    Ce check est un peu particulier : il consomme une copie de la classe,
    pas l'instance déjà construite. On utilise le mécanisme white-box
    de la classe pour simuler la corruption.
    """
    from topology import ToroidalGraph  # type: ignore
    g = ToroidalGraph()
    g._add_edge_unchecked("TRT_RAI", "OUT_LIN")  # noqa: SLF001
    try:
        g._verify_invariant_I1()  # noqa: SLF001
    except RuntimeError as exc:
        return CheckResult(
            passed=True,
            evidence=f"Exception correctement levée après corruption : {exc}",
        )
    return CheckResult(
        passed=False,
        evidence="ToroidalGraph n'a PAS levé d'exception malgré violation manuelle de I1.",
    )


__all__ = [
    "deterministic_inference",
    "filter_only_at_eth_out_boundary",
    "max_steps_strict",
    "module_count_is_twelve",
    "no_direct_reasoning_to_output",
    "no_runtime_direct_reasoning_to_output",
    "output_keys_are_outputs_only",
    "perception_strict_validation",
    "self_check_at_construction",
    "sparsity_is_exact",
]
