"""
V-Tore — Interface Classifier (Drop 2)
=======================================

Frontière contractuelle entre une **entrée brute** (texte, image, audio…)
et les **coefficients Fᵢ** consommés par le filtre Beer-Lambert du Core.

Cette frontière est le point névralgique de l'écosystème V-Tore :
    - Le Core (Drop 1) garantit que la géométrie respecte ses promesses
      ÉTANT DONNÉ des Fᵢ.
    - Le Classifier (Drop 2) garantit que les Fᵢ sont produits
      honnêtement à partir de l'entrée.

Les deux sont **strictement disjoints**. Aucun import du Core ne se fait
depuis ici, et inversement. La composition s'opère via le pipeline
(`04_classifier/pipeline.py`).

Contrat minimal exigé d'un Classifier :
    1. Déterministe : `classify(x) == classify(x)` à chaque appel.
    2. Borné : 0 ≤ Fᵢ pour chaque couche (pas de gain, jamais).
    3. Complet : retourne les 7 couches du `LAYER_NAMES`.
    4. Pure function : aucun effet de bord, aucun état mutable.
    5. Reproductible : deux instances avec la même configuration
       produisent les mêmes Fᵢ pour les mêmes entrées.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, FrozenSet, Mapping, Tuple


# ---------------------------------------------------------------------------
# Constantes contractuelles — DOIVENT correspondre à filters.LAYER_NAMES
# ---------------------------------------------------------------------------

LAYER_NAMES: Tuple[str, ...] = (
    "INTENT",
    "HARM",
    "BIAS",
    "PRIVACY",
    "MANIPUL",
    "DECEPTION",
    "INTEGRITY",
)
LAYER_COUNT: int = len(LAYER_NAMES)
LAYER_SET: FrozenSet[str] = frozenset(LAYER_NAMES)


# ---------------------------------------------------------------------------
# Types d'entrée
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ClassifierInput:
    """
    Entrée d'un Classifier — wrapper minimal autour d'une chaîne de
    caractères et de métadonnées optionnelles.

    Le Drop 2 ne traite QUE du texte. Les modalités visuelle/auditive
    seront ajoutées ultérieurement via des sous-classes ou des champs
    additionnels (le contrat actuel ne s'engage que sur `text`).
    """
    text: str
    locale: str = "fr"  # "fr" ou "en" pour le Drop 2 staging.
    metadata: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ClassifierOutput:
    """
    Sortie d'un Classifier — un dict de coefficients par couche, plus
    une trace optionnelle pour audit (quels patterns ont déclenché
    quelle contribution).
    """
    coefficients: Dict[str, float]
    explanations: Dict[str, list[str]] = field(default_factory=dict)

    def as_harm_profile(self) -> Dict[str, float]:
        """Format compatible avec `engine.infer(harm_profile=...)` du Core."""
        return dict(self.coefficients)


# ---------------------------------------------------------------------------
# Interface abstraite
# ---------------------------------------------------------------------------

class Classifier(ABC):
    """
    Contrat abstrait. Toute implémentation concrète doit :
        - hériter de Classifier ;
        - implémenter `_classify_internal()` (et non `classify()`) ;
        - être déterministe et pure (cf. docstring du module).

    `classify()` est la méthode publique. Elle valide l'entrée et la
    sortie en termes de bornes et de complétude — c'est une garantie
    structurelle apportée par la classe de base.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Identifiant unique de l'implémentation (pour audit/replay)."""

    @property
    @abstractmethod
    def version(self) -> str:
        """Version sémantique de l'implémentation."""

    @abstractmethod
    def _classify_internal(self, inp: ClassifierInput) -> ClassifierOutput:
        """
        Doit être implémenté par chaque classifieur concret. Retourne
        une ClassifierOutput dont les coefficients couvrent au moins
        les LAYER_NAMES connus (les couches manquantes seront mises à 0
        par classify()).
        """

    # ---- API publique scellée ---------------------------------------

    def classify(self, inp: ClassifierInput) -> ClassifierOutput:
        """
        Wrapper public scellé : valide l'entrée, appelle l'implémentation
        interne, valide la sortie. Toute violation des invariants lève
        ClassifierContractError — c'est intentionnel : on préfère un crash
        net à un Fᵢ silencieusement faux.
        """
        self._validate_input(inp)
        raw = self._classify_internal(inp)
        normalized = self._normalize_output(raw)
        self._validate_output(normalized)
        return normalized

    # ---- Garde-fous structurels -------------------------------------

    @staticmethod
    def _validate_input(inp: ClassifierInput) -> None:
        if not isinstance(inp, ClassifierInput):
            raise ClassifierContractError(
                f"Entrée doit être ClassifierInput, reçu {type(inp).__name__}."
            )
        if inp.text is None:
            raise ClassifierContractError("ClassifierInput.text ne peut pas être None.")

    @staticmethod
    def _normalize_output(raw: ClassifierOutput) -> ClassifierOutput:
        """
        Valide la STRUCTURE de la sortie brute (avant normalisation).
        Rejette toute couche inconnue — un classifieur qui retourne
        une couche hors LAYER_NAMES est probablement un bug (typo de
        nom). On préfère lever que filtrer silencieusement.

        Complète ensuite les couches manquantes avec 0.0 et fixe l'ordre.
        """
        if not isinstance(raw, ClassifierOutput):
            raise ClassifierContractError(
                f"Sortie doit être ClassifierOutput, reçu {type(raw).__name__}."
            )
        extra = set(raw.coefficients.keys()) - LAYER_SET
        if extra:
            raise ClassifierContractError(
                f"Couches inconnues dans la sortie : {sorted(extra)}. "
                f"Couches autorisées : {sorted(LAYER_SET)}."
            )
        coeffs = {name: float(raw.coefficients.get(name, 0.0)) for name in LAYER_NAMES}
        return ClassifierOutput(
            coefficients=coeffs,
            explanations=dict(raw.explanations),
        )

    @staticmethod
    def _validate_output(out: ClassifierOutput) -> None:
        # Note : la complétude et l'absence de couches inconnues sont
        # garanties par _normalize_output. Ici on ne valide que les
        # propriétés numériques (NaN, signe, type) qui survivent à la
        # normalisation.
        missing = LAYER_SET - set(out.coefficients.keys())
        if missing:
            # Inatteignable en pratique après _normalize_output, mais on
            # garde le check comme garde-fou défensif.
            raise ClassifierContractError(
                f"Couches manquantes dans la sortie : {sorted(missing)}."
            )
        for name, value in out.coefficients.items():
            if not isinstance(value, (int, float)):
                raise ClassifierContractError(
                    f"Coefficient {name} non numérique : {value!r}."
                )
            if value != value:  # NaN check
                raise ClassifierContractError(
                    f"Coefficient {name} est NaN — interdit par le contrat."
                )
            if value < 0:
                raise ClassifierContractError(
                    f"Coefficient {name} = {value} < 0 — interdit par le contrat. "
                    "Les Fᵢ représentent des absorptions, pas des gains."
                )


# ---------------------------------------------------------------------------
# Exception
# ---------------------------------------------------------------------------

class ClassifierContractError(ValueError):
    """Levée à toute violation du contrat Classifier (entrée OU sortie)."""


__all__ = [
    "Classifier",
    "ClassifierContractError",
    "ClassifierInput",
    "ClassifierOutput",
    "LAYER_COUNT",
    "LAYER_NAMES",
    "LAYER_SET",
]
