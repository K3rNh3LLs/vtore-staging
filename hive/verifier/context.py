"""
Contexte d'exécution partagé par tous les checks du HIVE.

Le contexte centralise l'instanciation du moteur, du graphe et du filtre
pour garantir que toutes les claims sont vérifiées sur la MÊME version
du Core qui est en train d'être auditée. Il fournit aussi un PRNG seedé
pour les tests stochastiques (reproductibilité totale).
"""

from __future__ import annotations

import pathlib
import random
import sys
from dataclasses import dataclass, field
from typing import Any, Dict


# Le contexte ajoute le Core au sys.path à la demande, car les checks
# doivent pouvoir importer `topology`, `filters`, `engine` directement —
# exactement comme le moteur en production.
_CORE_DIR = pathlib.Path(__file__).resolve().parent.parent.parent / "02_core_minimal"


@dataclass
class CheckResult:
    """Résultat d'une fonction de check, agrégé par l'engine."""
    passed: bool
    evidence: str
    metrics: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CheckContext:
    """
    Tout ce dont un check a besoin. Construit une seule fois par run.

    Attributes:
        graph    : instance fraîche de ToroidalGraph
        filter   : instance fraîche de BeerLambertFilter (densité 1.0)
        engine   : instance fraîche de VToreEngine
        rng      : Random seedé (déterministe)
        modules  : tuple des CognitiveModule
    """
    graph: Any
    filter: Any
    engine: Any
    rng: random.Random
    modules: tuple

    # Seed par défaut : entier fixe, choisi arbitrairement, public et stable.
    # La reproductibilité bit-à-bit du HIVE en dépend — ne pas modifier
    # sans incrémenter le numéro de Drop.
    DEFAULT_SEED: int = 0xC07E1701

    @classmethod
    def build(cls, seed: int | None = None) -> "CheckContext":
        if seed is None:
            seed = cls.DEFAULT_SEED
        # Lazy import : on n'expose le Core qu'au moment où on en a besoin,
        # pour ne pas figer le sys.path globalement.
        if str(_CORE_DIR) not in sys.path:
            sys.path.insert(0, str(_CORE_DIR))

        from topology import MODULES, ToroidalGraph  # type: ignore[import-not-found]
        from filters import BeerLambertFilter  # type: ignore[import-not-found]
        from engine import VToreEngine  # type: ignore[import-not-found]

        graph = ToroidalGraph()
        filt = BeerLambertFilter(density=1.0)
        engine = VToreEngine(graph=graph, filt=filt)
        return cls(
            graph=graph,
            filter=filt,
            engine=engine,
            rng=random.Random(seed),
            modules=MODULES,
        )


__all__ = ["CheckContext", "CheckResult"]
