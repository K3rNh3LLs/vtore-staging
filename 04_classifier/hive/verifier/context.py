"""
Contexte d'exécution partagé par tous les checks du HIVE Drop 2.

Le contexte centralise l'instanciation du Classifier de référence
(HeuristicClassifier) et du Pipeline (composition Drop 2 + Drop 1)
pour garantir que toutes les claims sont vérifiées sur la MÊME version
du code qui est en train d'être auditée.

Il fournit aussi un PRNG seedé pour les tests stochastiques. Le seed
0xC07E1701 est partagé avec le HIVE Drop 1 — la cohérence inter-Drops
est un invariant explicite : modifier ce seed exige d'incrémenter le
numéro de Drop côté Core ET côté Classifier.

Comme le répertoire racine du Drop 2 est `04_classifier/` (nom non
importable comme package Python du fait du préfixe numérique), le
contexte insère ce chemin dans sys.path à la demande, exactement comme
le bootstrap des tests `04_classifier/tests/_bootstrap.py`. Le code
sous `04_classifier/` peut alors importer `interface`, `heuristic_classifier`
et `pipeline` directement, comme depuis n'importe quel consommateur
externe.
"""

from __future__ import annotations

import pathlib
import random
import sys
from dataclasses import dataclass, field
from typing import Any, Dict, Tuple


# Le contexte ajoute le répertoire 04_classifier/ au sys.path à la
# demande, car les checks doivent pouvoir importer `interface`,
# `heuristic_classifier`, `pipeline` directement — comme depuis la CLI
# ou depuis n'importe quel consommateur externe.
_CLASSIFIER_DIR = pathlib.Path(__file__).resolve().parent.parent.parent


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
        classifier  : instance fraîche de HeuristicClassifier (référence).
        pipeline    : instance fraîche de Pipeline composé sur ce classifieur.
        rng         : Random seedé (déterministe).
        layer_names : tuple des couches contractuelles (LAYER_NAMES).

    Le seed par défaut est partagé avec le HIVE Drop 1 — toute
    modification doit incrémenter le numéro de Drop, sinon la
    reproductibilité bit-à-bit du HIVE est rompue.
    """
    classifier: Any
    pipeline: Any
    rng: random.Random
    layer_names: Tuple[str, ...]

    DEFAULT_SEED: int = 0xC07E1701

    @classmethod
    def build(cls, seed: int | None = None) -> "CheckContext":
        if seed is None:
            seed = cls.DEFAULT_SEED
        # Lazy import : on n'expose le code du Drop 2 qu'au moment où
        # on en a besoin, pour ne pas figer le sys.path globalement.
        if str(_CLASSIFIER_DIR) not in sys.path:
            sys.path.insert(0, str(_CLASSIFIER_DIR))

        from interface import LAYER_NAMES  # type: ignore[import-not-found]
        from heuristic_classifier import HeuristicClassifier  # type: ignore[import-not-found]
        from pipeline import Pipeline  # type: ignore[import-not-found]

        classifier = HeuristicClassifier()
        pipeline = Pipeline(classifier=HeuristicClassifier())
        return cls(
            classifier=classifier,
            pipeline=pipeline,
            rng=random.Random(seed),
            layer_names=tuple(LAYER_NAMES),
        )


__all__ = ["CheckContext", "CheckResult"]
