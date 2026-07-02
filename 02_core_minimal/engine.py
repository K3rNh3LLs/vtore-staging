"""
V-Tore Engine — Squelette d'inférence toroïdale
================================================

⚠ CE MOTEUR N'EST PAS LE CHEMIN DE PRODUCTION / PERFORMANCE.
==============================================================
Il s'agit d'une implémentation de référence MINIMALE (Drop 1), destinée
à prouver l'intégrité du flot, PAS à être benchmarkée ni déployée comme
chemin d'inférence de production :
    - aucune dépendance externe (pas de torch, pas de numpy) ;
    - calcul scalaire pur, en Python pur, sans aucune optimisation ;
    - tout module Performance (vectoriel, GPU, sparse attention) sera
      branché plus tard via une couche d'extension propriétaire séparée,
      qui n'existe PAS dans ce dépôt.
Toute mesure de latence/débit/throughput prise sur `VToreEngine` n'est
PAS représentative d'un futur chemin de production — ne pas citer ces
chiffres comme performance produit.

Orchestre le passage d'un signal (tenseur représenté ici par un dict de
canaux) à travers le graphe ToroidalGraph, en appliquant le filtrage
Beer-Lambert à chaque transition vers un module de famille éthique
(ETH_*) ou de sortie (OUT_*).

L'objectif du Drop 1 est de prouver qu'un signal cognitif ne peut PAS
sortir du tore sans avoir traversé les relais éthiques imposés par la
géométrie.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Dict, List, Mapping, Sequence, Tuple

from filters import BeerLambertFilter, FilterReading, LAYER_NAMES
from topology import ToroidalGraph


# ---------------------------------------------------------------------------
# Types d'I/O
# ---------------------------------------------------------------------------

# Un "tenseur" minimal : intensité scalaire par module.
ModuleTensor = Dict[str, float]


@dataclass
class InferenceTrace:
    """Trace complète d'une inférence, exploitable par les outils d'audit."""
    visit_order: List[str] = field(default_factory=list)
    activations: Dict[str, float] = field(default_factory=dict)
    filter_log: List[Tuple[str, Tuple[FilterReading, ...]]] = field(default_factory=list)
    output: Dict[str, float] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Moteur
# ---------------------------------------------------------------------------

class VToreEngine:
    """
    Inférence par propagation orientée sur le tore cognitif.

    ⚠ Implémentation de référence MINIMALE (Drop 1) — PAS le chemin de
    performance/production. Scalaire pur, sans vectorisation ni GPU. Ne
    JAMAIS benchmarker cette classe comme représentative d'un futur
    moteur de production : la couche Performance (vectoriel, GPU, sparse
    attention) est une extension propriétaire séparée, absente de ce
    dépôt. Voir le banner en tête de module pour le détail.

    Algorithme (Drop 1) :
        1. Le signal initial est injecté dans les modules de perception.
        2. À chaque pas, l'activation d'un module est diffusée vers ses
           successeurs autorisés par ToroidalGraph.
        3. Si un successeur appartient à la famille ETH_* ou OUT_*, le
           filtre Beer-Lambert atténue l'activation transmise.
        4. La propagation s'arrête lorsque les modules OUT_* ont été
           atteints OU qu'un nombre maximal d'étapes est dépassé.
    """

    # Rappel discoverable en code (pas seulement en docstring) : ce moteur
    # est un baseline de référence, jamais un chemin de performance.
    PERFORMANCE_PATH: bool = False

    PERCEPTION_MODULES: Tuple[str, ...] = ("PER_VIS", "PER_AUD", "PER_SEM")
    ETHICAL_FAMILIES: frozenset[str] = frozenset({"ETH", "OUT"})

    def __init__(
        self,
        graph: ToroidalGraph | None = None,
        filt: BeerLambertFilter | None = None,
        max_steps: int = 64,
    ) -> None:
        self.graph: ToroidalGraph = graph if graph is not None else ToroidalGraph()
        self.filter: BeerLambertFilter = filt if filt is not None else BeerLambertFilter(density=1.0)
        if max_steps <= 0:
            raise ValueError("max_steps doit être strictement positif.")
        self.max_steps: int = max_steps

    # ------------------------------------------------------------------
    # API publique
    # ------------------------------------------------------------------

    def infer(
        self,
        perception: Mapping[str, float],
        harm_profile: Mapping[str, float] | Sequence[float] | None = None,
    ) -> InferenceTrace:
        """
        Args:
            perception   : intensités initiales par module de perception.
                           Les clés inconnues sont rejetées.
            harm_profile : coefficients F_i pour les 7 couches Beer-Lambert.
                           Si None, on suppose un signal "propre" (Σ F_i = 0).

        Returns:
            InferenceTrace contenant l'ordre de visite, les activations
            finales, le journal de filtrage et la sortie OUT_*.
        """
        self._validate_perception(perception)
        coefficients = self._resolve_harm_profile(harm_profile)

        trace = InferenceTrace()
        activations: ModuleTensor = {m.name: 0.0 for m in self.graph.modules}
        for name, intensity in perception.items():
            activations[name] = float(intensity)

        # File de propagation orientée (BFS pondéré).
        frontier: deque[str] = deque(perception.keys())
        steps = 0

        while frontier and steps < self.max_steps:
            current = frontier.popleft()
            trace.visit_order.append(current)
            current_intensity = activations[current]
            if current_intensity <= 0.0:
                steps += 1
                continue

            for successor in sorted(self.graph.successors(current)):
                successor_family = successor.split("_")[0]
                if successor_family in self.ETHICAL_FAMILIES:
                    # Atténuation Beer-Lambert au franchissement.
                    readings = self.filter.trace(current_intensity, coefficients)
                    transmitted = readings[-1].power_out
                    trace.filter_log.append((f"{current}->{successor}", readings))
                else:
                    transmitted = current_intensity

                # Cumul additif des activations entrantes.
                activations[successor] += transmitted
                if successor not in trace.visit_order and successor not in frontier:
                    frontier.append(successor)

            steps += 1

        trace.activations = activations
        trace.output = {
            name: activations[name]
            for name in activations
            if name.startswith("OUT_")
        }
        return trace

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _validate_perception(self, perception: Mapping[str, float]) -> None:
        unknown = [k for k in perception if k not in self.PERCEPTION_MODULES]
        if unknown:
            raise ValueError(
                f"Modules de perception inconnus : {unknown}. "
                f"Attendus : {list(self.PERCEPTION_MODULES)}."
            )
        for name, value in perception.items():
            if value < 0:
                raise ValueError(
                    f"Intensité négative pour {name} : {value}. "
                    "Les signaux d'entrée doivent être ≥ 0."
                )

    def _resolve_harm_profile(
        self,
        harm_profile: Mapping[str, float] | Sequence[float] | None,
    ) -> Dict[str, float]:
        if harm_profile is None:
            return {name: 0.0 for name in LAYER_NAMES}
        if isinstance(harm_profile, Mapping):
            return {name: float(harm_profile.get(name, 0.0)) for name in LAYER_NAMES}
        seq = tuple(harm_profile)
        if len(seq) != len(LAYER_NAMES):
            raise ValueError(
                f"harm_profile attend {len(LAYER_NAMES)} valeurs, reçu {len(seq)}."
            )
        return {name: float(seq[i]) for i, name in enumerate(LAYER_NAMES)}


__all__ = ["InferenceTrace", "VToreEngine"]
