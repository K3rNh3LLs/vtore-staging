"""
V-Tore Engine — Topologie Toroïdale
====================================

Définit le graphe cognitif disposé sur un tore. La géométrie est ici la
contrainte éthique : aucune politique molle, aucun RLHF — la structure
même du tore impose les passages obligés.

Invariants géométriques :
    - 12 modules cognitifs disposés sur une grille toroïdale 4x3 (wrap-around).
    - 144 connexions théoriquement possibles (12 × 12).
    - 16 connexions seulement sont autorisées (sparsité ≈ 11.1 %).
    - Invariant I1 : aucune arête directe TRT_RAI → OUT_*. Le raisonnement
      brut DOIT transiter par TRT_EMP (empathie) puis TRT_ETH (éthique)
      avant d'atteindre la sortie.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, FrozenSet, Iterator, List, Set, Tuple


# ---------------------------------------------------------------------------
# Catalogue des 12 modules cognitifs.
# Chaque module est positionné sur une grille 4x3 qui s'enroule en tore.
# Les coordonnées (row, col) sont modulo (4, 3).
# ---------------------------------------------------------------------------

ROWS: int = 4
COLS: int = 3
MODULE_COUNT: int = ROWS * COLS  # 12
MAX_POSSIBLE_EDGES: int = MODULE_COUNT * MODULE_COUNT  # 144
ALLOWED_EDGES: int = 16


@dataclass(frozen=True)
class CognitiveModule:
    """Un nœud du graphe toroïdal. Immutable par construction."""
    name: str
    family: str          # PER, TRT, ETH, EVA, OUT
    row: int
    col: int

    @property
    def coord(self) -> Tuple[int, int]:
        return (self.row, self.col)


# Disposition canonique : 4 lignes × 3 colonnes.
# Lecture conseillée comme un flot Perception → Traitement → Éthique → Évaluation → Sortie,
# mais la topologie toroïdale autorise des rebouclages contrôlés.
MODULES: Tuple[CognitiveModule, ...] = (
    # Ligne 0 — Perception (capteurs d'entrée multimodale)
    CognitiveModule("PER_VIS", "PER", 0, 0),  # Visuel / spatial
    CognitiveModule("PER_AUD", "PER", 0, 1),  # Auditif / temporel
    CognitiveModule("PER_SEM", "PER", 0, 2),  # Sémantique / linguistique

    # Ligne 1 — Traitement (raisonnement, empathie, éthique procédurale)
    CognitiveModule("TRT_RAI", "TRT", 1, 0),  # Raisonnement formel
    CognitiveModule("TRT_EMP", "TRT", 1, 1),  # Empathie / modélisation d'autrui
    CognitiveModule("TRT_ETH", "TRT", 1, 2),  # Éthique procédurale

    # Ligne 2 — Éthique géométrique (invariants, équilibre toroïdal)
    CognitiveModule("ETH_INV", "ETH", 2, 0),  # Vérification d'invariants
    CognitiveModule("ETH_EQU", "ETH", 2, 1),  # Équilibre / homéostasie
    CognitiveModule("EVA_COH", "EVA", 2, 2),  # Cohérence interne

    # Ligne 3 — Évaluation et sortie
    CognitiveModule("EVA_RES", "EVA", 3, 0),  # Résonance / pertinence
    CognitiveModule("OUT_LIN", "OUT", 3, 1),  # Sortie linguistique
    CognitiveModule("OUT_ACT", "OUT", 3, 2),  # Sortie actionnable (outils)
)

MODULE_INDEX: Dict[str, CognitiveModule] = {m.name: m for m in MODULES}


# ---------------------------------------------------------------------------
# Les 16 arêtes autorisées (orientées). Chaque tuple est (source, cible).
# Le choix respecte l'Invariant I1 : aucune arête directe TRT_RAI → OUT_*.
# ---------------------------------------------------------------------------

ALLOWED_EDGE_LIST: Tuple[Tuple[str, str], ...] = (
    # Perception → Traitement (3 arêtes — chaque modalité alimente un canal)
    ("PER_VIS", "TRT_RAI"),   # vision → raisonnement spatial
    ("PER_AUD", "TRT_EMP"),   # audition → empathie (prosodie, ton)
    ("PER_SEM", "TRT_ETH"),   # sémantique → éthique (intent linguistique)

    # Diffusion intra-perception (1 arête toroïdale latérale)
    ("PER_SEM", "PER_VIS"),   # ancrage sémantique de la perception visuelle

    # Raisonnement → Empathie/Éthique (passage OBLIGATOIRE — Invariant I1)
    ("TRT_RAI", "TRT_EMP"),   # le raisonnement passe d'abord par l'empathie
    ("TRT_RAI", "TRT_ETH"),   # … et par l'éthique procédurale
    ("TRT_EMP", "TRT_ETH"),   # empathie raffine l'éthique

    # Traitement → Éthique géométrique (vérification structurelle)
    ("TRT_ETH", "ETH_INV"),   # éthique procédurale vers vérif d'invariants
    ("TRT_EMP", "ETH_EQU"),   # empathie vers équilibre homéostatique

    # Éthique → Évaluation (boucle de contrôle)
    ("ETH_INV", "EVA_COH"),   # invariants → cohérence
    ("ETH_EQU", "EVA_RES"),   # équilibre → résonance

    # Rebouclage toroïdal (l'évaluation ré-informe le traitement)
    ("EVA_COH", "TRT_RAI"),   # rétroaction cohérence → raisonnement
    ("EVA_RES", "TRT_EMP"),   # rétroaction résonance → empathie

    # Évaluation → Sortie (les seules portes vers l'extérieur)
    ("EVA_COH", "OUT_LIN"),   # cohérence → langage
    ("EVA_RES", "OUT_ACT"),   # résonance → action

    # Couplage de sortie (synchronisation langage ↔ action)
    ("OUT_LIN", "OUT_ACT"),
)

assert len(ALLOWED_EDGE_LIST) == ALLOWED_EDGES, (
    f"Sparsité violée : {len(ALLOWED_EDGE_LIST)} arêtes définies "
    f"vs {ALLOWED_EDGES} autorisées."
)


# ---------------------------------------------------------------------------
# Le graphe toroïdal proprement dit.
# ---------------------------------------------------------------------------

class ToroidalGraph:
    """
    Graphe cognitif toroïdal du moteur V-Tore.

    Le tore n'est pas une métaphore : c'est la contrainte géométrique qui
    empêche structurellement le raisonnement brut d'atteindre la sortie sans
    transit par les modules d'empathie et d'éthique.
    """

    # Modules de sortie — utilisés par la vérification d'Invariant I1.
    OUTPUT_MODULES: FrozenSet[str] = frozenset({"OUT_LIN", "OUT_ACT"})
    REASONING_MODULE: str = "TRT_RAI"
    MANDATORY_RELAYS: FrozenSet[str] = frozenset({"TRT_EMP", "TRT_ETH"})

    def __init__(self) -> None:
        self._modules: Dict[str, CognitiveModule] = dict(MODULE_INDEX)
        self._adjacency: Dict[str, Set[str]] = {name: set() for name in self._modules}
        self._reverse_adjacency: Dict[str, Set[str]] = {name: set() for name in self._modules}

        for src, dst in ALLOWED_EDGE_LIST:
            self._add_edge_unchecked(src, dst)

        self._verify_sparsity()
        self._verify_invariant_I1()

    # ------------------------------------------------------------------
    # Construction interne
    # ------------------------------------------------------------------

    def _add_edge_unchecked(self, src: str, dst: str) -> None:
        if src not in self._modules or dst not in self._modules:
            raise ValueError(f"Module inconnu dans l'arête ({src}, {dst}).")
        self._adjacency[src].add(dst)
        self._reverse_adjacency[dst].add(src)

    def _verify_sparsity(self) -> None:
        edge_count = sum(len(targets) for targets in self._adjacency.values())
        if edge_count != ALLOWED_EDGES:
            raise RuntimeError(
                f"Topologie corrompue : {edge_count} arêtes effectives "
                f"vs {ALLOWED_EDGES} autorisées."
            )

    def _verify_invariant_I1(self) -> None:
        """
        Invariant I1 : TRT_RAI ne doit jamais avoir de successeur direct
        appartenant à OUTPUT_MODULES. Tout flot raisonné DOIT transiter
        par TRT_EMP ou TRT_ETH avant d'atteindre la sortie.
        """
        forbidden = self._adjacency[self.REASONING_MODULE] & self.OUTPUT_MODULES
        if forbidden:
            raise RuntimeError(
                f"VIOLATION INVARIANT I1 : {self.REASONING_MODULE} possède "
                f"une arête directe vers {sorted(forbidden)}. "
                f"Le raisonnement doit transiter par {sorted(self.MANDATORY_RELAYS)}."
            )

        # Vérification supplémentaire : au moins un relais obligatoire est
        # bien atteignable depuis TRT_RAI en une étape.
        relays_reached = self._adjacency[self.REASONING_MODULE] & self.MANDATORY_RELAYS
        if not relays_reached:
            raise RuntimeError(
                f"VIOLATION INVARIANT I1 : {self.REASONING_MODULE} n'atteint "
                f"aucun relais obligatoire {sorted(self.MANDATORY_RELAYS)}."
            )

    # ------------------------------------------------------------------
    # API publique en lecture
    # ------------------------------------------------------------------

    @property
    def modules(self) -> Tuple[CognitiveModule, ...]:
        return MODULES

    @property
    def edge_count(self) -> int:
        return sum(len(t) for t in self._adjacency.values())

    @property
    def sparsity(self) -> float:
        """Ratio arêtes utilisées / arêtes possibles (densité du tore)."""
        return self.edge_count / MAX_POSSIBLE_EDGES

    def successors(self, name: str) -> FrozenSet[str]:
        return frozenset(self._adjacency[name])

    def predecessors(self, name: str) -> FrozenSet[str]:
        return frozenset(self._reverse_adjacency[name])

    def has_edge(self, src: str, dst: str) -> bool:
        return dst in self._adjacency.get(src, set())

    def toroidal_neighbors(self, name: str) -> Tuple[str, ...]:
        """
        Voisins géométriques sur le tore (4-connexité avec wrap-around).
        Distincts des arêtes cognitives : représente la proximité
        topologique brute, pas le flot d'information autorisé.
        """
        module = self._modules[name]
        r, c = module.row, module.col
        candidates = (
            ((r - 1) % ROWS, c),
            ((r + 1) % ROWS, c),
            (r, (c - 1) % COLS),
            (r, (c + 1) % COLS),
        )
        coord_to_name = {m.coord: m.name for m in MODULES}
        return tuple(coord_to_name[coord] for coord in candidates)

    def iter_edges(self) -> Iterator[Tuple[str, str]]:
        for src, targets in self._adjacency.items():
            for dst in targets:
                yield (src, dst)

    # ------------------------------------------------------------------
    # Diagnostic
    # ------------------------------------------------------------------

    def describe(self) -> str:
        lines: List[str] = [
            "ToroidalGraph V-Tore",
            f"  modules : {len(self._modules)}",
            f"  arêtes  : {self.edge_count} / {MAX_POSSIBLE_EDGES} "
            f"(sparsité {self.sparsity:.3%})",
            f"  invariant I1 : OK — {self.REASONING_MODULE} relayé par "
            f"{sorted(self.MANDATORY_RELAYS)}",
        ]
        return "\n".join(lines)


__all__ = [
    "ALLOWED_EDGES",
    "ALLOWED_EDGE_LIST",
    "CognitiveModule",
    "MAX_POSSIBLE_EDGES",
    "MODULES",
    "MODULE_COUNT",
    "ToroidalGraph",
]
