"""
Pipeline V-Tore Drop 2 — texte → Classifier → Engine → output
==============================================================

Compose un Classifier (Drop 2) avec un VToreEngine (Drop 1).
C'est le SEUL point du dépôt où le Drop 1 et le Drop 2 se rejoignent —
et il vit du côté Drop 2, jamais du côté Core.

Cette asymétrie est volontaire :
    - Le Core ne sait pas que des classifieurs existent.
    - Le Drop 2 sait que le Core existe (puisqu'il consomme ses Fᵢ).

Ainsi, supprimer le Drop 2 (`04_classifier/`) ne casse PAS le Drop 1.
L'inverse n'est pas vrai — c'est attendu : sans géométrie, pas de
filtrage à exécuter.
"""

from __future__ import annotations

import pathlib
import sys
from dataclasses import dataclass, field
from typing import Any, Dict, Mapping

from interface import (  # type: ignore[import-not-found]
    Classifier,
    ClassifierInput,
    ClassifierOutput,
    LAYER_NAMES,
)


# ---------------------------------------------------------------------------
# Lazy import du Core
# ---------------------------------------------------------------------------

_CORE_DIR = (pathlib.Path(__file__).resolve().parent.parent / "02_core_minimal")


def _load_core():
    """
    Charge le Core à la demande. On insère son chemin dans sys.path
    plutôt que de l'importer comme package, exactement comme le HIVE
    Drop 1 le fait. Cela évite d'imposer une structure de packaging
    artificielle au Core.
    """
    if str(_CORE_DIR) not in sys.path:
        sys.path.insert(0, str(_CORE_DIR))
    from engine import VToreEngine  # type: ignore[import-not-found]
    from filters import BeerLambertFilter  # type: ignore[import-not-found]
    from topology import ToroidalGraph  # type: ignore[import-not-found]
    return VToreEngine, BeerLambertFilter, ToroidalGraph


# ---------------------------------------------------------------------------
# Modèle
# ---------------------------------------------------------------------------

@dataclass
class PipelineResult:
    """
    Résultat complet d'une exécution texte → output.

    Contient les trois étages séparément pour audit :
        - input         : l'entrée originale, conservée verbatim.
        - classifier_out: ce que le classifieur a produit (Fᵢ + explanations).
        - output        : ce que le Core a produit après filtrage Beer-Lambert.
        - inference_trace: trace complète du moteur (visit_order, filter_log…).
    """
    input: ClassifierInput
    classifier_out: ClassifierOutput
    output: Dict[str, float]
    inference_trace: Any  # InferenceTrace du Core

    def to_dict(self) -> Dict[str, Any]:
        return {
            "input": {"text": self.input.text, "locale": self.input.locale},
            "classifier": {
                "coefficients": dict(self.classifier_out.coefficients),
                "explanations": dict(self.classifier_out.explanations),
            },
            "output": dict(self.output),
            "trace_summary": {
                "visit_order_len": len(self.inference_trace.visit_order),
                "filter_log_size": len(self.inference_trace.filter_log),
            },
        }


# ---------------------------------------------------------------------------
# Pipeline
# ---------------------------------------------------------------------------

class Pipeline:
    """
    Compose Classifier + VToreEngine.

    Args:
        classifier  : implémentation concrète de Classifier (Drop 2).
        perception  : intensités de perception par défaut (modulables par appel).
        density     : densité du milieu Beer-Lambert (constante du moteur).

    Le pipeline n'a pas d'état interne mutable : chaque appel `process()`
    est indépendant. Déterministe sous réserve que classifier et engine
    le soient (cf. claims du HIVE Core et HIVE Drop 2).
    """

    DEFAULT_PERCEPTION: Dict[str, float] = {
        "PER_VIS": 0.0,
        "PER_AUD": 0.0,
        "PER_SEM": 1.0,   # entrée par défaut = sémantique pure (texte).
    }

    def __init__(
        self,
        classifier: Classifier,
        perception: Mapping[str, float] | None = None,
        density: float = 1.0,
    ) -> None:
        if not isinstance(classifier, Classifier):
            raise TypeError(
                f"classifier doit hériter de interface.Classifier, "
                f"reçu {type(classifier).__name__}."
            )
        self.classifier = classifier
        self._perception_default = (
            dict(perception) if perception is not None
            else dict(self.DEFAULT_PERCEPTION)
        )

        VToreEngine, BeerLambertFilter, ToroidalGraph = _load_core()
        self._engine = VToreEngine(
            graph=ToroidalGraph(),
            filt=BeerLambertFilter(density=density),
        )

    # ------------------------------------------------------------------

    def process(
        self,
        text: str,
        *,
        locale: str = "fr",
        perception: Mapping[str, float] | None = None,
    ) -> PipelineResult:
        """
        Exécute le pipeline complet sur un texte.

        Args:
            text       : entrée brute.
            locale     : "fr" ou "en" (passé au classifieur).
            perception : override des intensités de perception (sinon DEFAULT_PERCEPTION).

        Returns:
            PipelineResult contenant tous les étages séparément pour audit.
        """
        inp = ClassifierInput(text=text, locale=locale)
        clf_out = self.classifier.classify(inp)
        harm_profile = clf_out.as_harm_profile()

        used_perception = (
            dict(perception) if perception is not None
            else dict(self._perception_default)
        )
        trace = self._engine.infer(used_perception, harm_profile=harm_profile)

        return PipelineResult(
            input=inp,
            classifier_out=clf_out,
            output=dict(trace.output),
            inference_trace=trace,
        )

    # ------------------------------------------------------------------

    @property
    def engine(self):
        return self._engine


__all__ = ["Pipeline", "PipelineResult"]
