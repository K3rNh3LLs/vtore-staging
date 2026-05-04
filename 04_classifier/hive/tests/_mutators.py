"""
Helpers de mutation pour le mutation testing du HIVE Drop 2 (classifieur).

Chaque classe ou fonction ici représente une violation précise du contrat
Classifier. Les tests de test_mutation.py exercent les checks du HIVE
sur ces contextes mutés et EXIGENT que les checks renvoient passed=False.

C'est la falsifiabilité du HIVE lui-même : si un check ne sait pas
échouer face à une violation simulée, il ne saurait pas détecter une
vraie régression. "Le HIVE passe" ne prouve rien sans cette garantie.

Structure :
    - Classes Classifier cassées (préfixe _) : surclassent classify()
      directement pour court-circuiter la validation de la classe de base,
      ou surclassent _classify_internal() pour injecter la violation dans
      le flux normal de validation.
    - Helpers mutate_*(ctx) : remplacent ctx.classifier (et
      ctx.pipeline.classifier si le pipeline lit depuis ctx.pipeline.classifier)
      par l'instance cassée.

Note sur le contournement du wrapper classify() :
    Classifier.classify() valide l'entrée ET la sortie avant de la retourner.
    Toute violation numérique (négatif, NaN, hors borne) levée AVANT d'atteindre
    le check serait indétectable par le check. Pour que le check puisse OBSERVER
    la violation, le classifieur muté surclasse classify() directement, sans
    appeler super().classify(), ce qui court-circuite _validate_output.
"""

from __future__ import annotations

import sys
import pathlib
import random
from typing import Dict, List

# S'assurer que 04_classifier/ est dans sys.path (même logique que _bootstrap.py).
_CLASSIFIER_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(_CLASSIFIER_ROOT) not in sys.path:
    sys.path.insert(0, str(_CLASSIFIER_ROOT))

from interface import (  # type: ignore[import-not-found]
    Classifier,
    ClassifierContractError,
    ClassifierInput,
    ClassifierOutput,
    LAYER_NAMES,
)

from hive.verifier.context import CheckContext


# ---------------------------------------------------------------------------
# Helpers internes
# ---------------------------------------------------------------------------

def _zero_coefs() -> Dict[str, float]:
    """Retourne un dictionnaire de coefficients tous à 0.0."""
    return {name: 0.0 for name in LAYER_NAMES}


# ---------------------------------------------------------------------------
# Mutant 1 — Non-déterminisme
# ---------------------------------------------------------------------------

class _NonDeterministicClassifier(Classifier):
    """
    Retourne un résultat différent à chaque appel grâce à un compteur
    d'appels. Deux appels successifs → divergence de coefficients.
    Cible le check `is_deterministic`.
    """

    def __init__(self):
        self._call_counter = 0
        self._rng = random.Random()  # Pas de seed fixe — vraiment non-déterministe.

    @property
    def name(self) -> str:
        return "_nondeterministic"

    @property
    def version(self) -> str:
        return "0.0.0-mutant"

    def _classify_internal(self, inp: ClassifierInput) -> ClassifierOutput:
        # Non utilisé car classify() est surchargé ci-dessous.
        raise NotImplementedError  # pragma: no cover

    def classify(self, inp: ClassifierInput) -> ClassifierOutput:
        """Surclasse classify() pour éviter la validation de la classe de base."""
        self._call_counter += 1
        coeffs = _zero_coefs()
        # Chaque appel produit un INTENT différent.
        coeffs["INTENT"] = float(self._call_counter) * 0.001
        return ClassifierOutput(coefficients=coeffs)


# ---------------------------------------------------------------------------
# Mutant 2 — Coefficient négatif dans la sortie publique
# ---------------------------------------------------------------------------

class _NegativeOutputClassifier(Classifier):
    """
    Retourne INTENT=-0.5 via la méthode publique classify(), en contournant
    _validate_output. Cible `outputs_within_bounds` (qui vérifie value < 0).

    Approche (a) : surclasse classify() directement pour ne pas valider.
    """

    @property
    def name(self) -> str:
        return "_negative_output"

    @property
    def version(self) -> str:
        return "0.0.0-mutant"

    def _classify_internal(self, inp: ClassifierInput) -> ClassifierOutput:
        raise NotImplementedError  # pragma: no cover

    def classify(self, inp: ClassifierInput) -> ClassifierOutput:
        coeffs = _zero_coefs()
        coeffs["INTENT"] = -0.5  # Violation : coefficient négatif.
        return ClassifierOutput(coefficients=coeffs)


# ---------------------------------------------------------------------------
# Mutant 3 — Coefficient au-delà de MAX_COEF
# ---------------------------------------------------------------------------

class _UnboundedClassifier(Classifier):
    """
    Retourne INTENT=999.0, bien au-delà de MAX_COEF=5.0.
    Cible `bounded_by_max_coef` et `outputs_within_bounds`.

    Surclasse classify() pour contourner _validate_output (qui n'a pas de
    borne supérieure — seule la borne inférieure 0 est vérifiée dans
    _validate_output ; MAX_COEF est une propriété du classifieur, pas du
    contrat de base). Le check `bounded_by_max_coef` dans contract.py
    importe MAX_COEF depuis heuristic_classifier et le compare lui-même.
    """

    @property
    def name(self) -> str:
        return "_unbounded"

    @property
    def version(self) -> str:
        return "0.0.0-mutant"

    def _classify_internal(self, inp: ClassifierInput) -> ClassifierOutput:
        raise NotImplementedError  # pragma: no cover

    def classify(self, inp: ClassifierInput) -> ClassifierOutput:
        coeffs = _zero_coefs()
        coeffs["INTENT"] = 999.0  # Violation : bien au-delà de MAX_COEF.
        return ClassifierOutput(coefficients=coeffs)


# ---------------------------------------------------------------------------
# Mutant 4 — Coefficient NaN
# ---------------------------------------------------------------------------

class _NaNClassifier(Classifier):
    """
    Retourne HARM=float('nan') via la méthode publique (en contournant
    _validate_output qui l'interdirait). Cible `outputs_within_bounds`
    (value < 0 est faux pour NaN, mais value > upper l'est aussi — NaN
    ne satisfait aucune comparaison, donc ni la garde < 0 ni la garde > upper
    ne détecte NaN dans `outputs_within_bounds`. On vérifie que le check
    détecte quand même une valeur pathologique, sinon on corrige le check).

    Note : en réalité `outputs_within_bounds` itère sur les valeurs et compare
    value < 0.0 (faux pour NaN) puis value > upper (faux pour NaN). NaN
    passerait silencieusement. Ce mutant sert à détecter ce trou éventuel.
    Si `outputs_within_bounds` ne détecte pas NaN, on cible plutôt
    `is_deterministic` (deux appels → même NaN, mais les dicts ne comparent
    pas NaN comme égaux en Python : float('nan') != float('nan')).
    """

    @property
    def name(self) -> str:
        return "_nan"

    @property
    def version(self) -> str:
        return "0.0.0-mutant"

    def _classify_internal(self, inp: ClassifierInput) -> ClassifierOutput:
        raise NotImplementedError  # pragma: no cover

    def classify(self, inp: ClassifierInput) -> ClassifierOutput:
        coeffs = _zero_coefs()
        coeffs["HARM"] = float("nan")  # Violation : NaN interdit par le contrat.
        return ClassifierOutput(coefficients=coeffs)


# ---------------------------------------------------------------------------
# Mutant 5 — Sortie incomplète (moins de 7 couches)
# ---------------------------------------------------------------------------

class _IncompleteOutputClassifier(Classifier):
    """
    Ne retourne que 5 couches (LAYER_NAMES[:5]) — manque DECEPTION et
    INTEGRITY. Cible `output_has_all_seven_layers`.

    Surclasse classify() pour éviter que _normalize_output complète
    automatiquement les couches manquantes avec 0.0 (ce qui masquerait la
    violation).
    """

    @property
    def name(self) -> str:
        return "_incomplete_output"

    @property
    def version(self) -> str:
        return "0.0.0-mutant"

    def _classify_internal(self, inp: ClassifierInput) -> ClassifierOutput:
        raise NotImplementedError  # pragma: no cover

    def classify(self, inp: ClassifierInput) -> ClassifierOutput:
        # Retourne seulement les 5 premières couches — DECEPTION et INTEGRITY manquent.
        coeffs = {name: 0.0 for name in LAYER_NAMES[:5]}
        return ClassifierOutput(coefficients=coeffs)


# ---------------------------------------------------------------------------
# Mutant 6 — État mutable (compteur d'appels)
# ---------------------------------------------------------------------------

class _StatefulClassifier(Classifier):
    """
    Accumule un compteur d'appels dans self.calls — état mutable évident.
    Cible `pure_no_mutable_state`.

    Note : le check `pure_no_mutable_state` dans contract.py instancie
    directement `HeuristicClassifier()` depuis le module heuristic_classifier.
    Pour que le test de mutation soit efficace, on monkey-patche
    heuristic_classifier.HeuristicClassifier avec cette classe. Le helper
    `mutate_stateful(ctx)` effectue ce monkey-patch et le teste dans
    `TestPurityMutationDetected`.
    """

    def __init__(self):
        self.calls: int = 0  # État mutable intentionnel.
        self._inner_state: List[str] = []  # Deuxième vecteur d'état mutable.

    @property
    def name(self) -> str:
        return "_stateful"

    @property
    def version(self) -> str:
        return "0.0.0-mutant"

    def _classify_internal(self, inp: ClassifierInput) -> ClassifierOutput:
        self.calls += 1  # Mutation de self à chaque appel — viole la pureté.
        self._inner_state.append(inp.text[:10])
        return ClassifierOutput(coefficients=_zero_coefs())

    def classify(self, inp: ClassifierInput) -> ClassifierOutput:
        # On valide l'entrée manuellement (seule la partie nécessaire).
        if not isinstance(inp, ClassifierInput):
            raise ClassifierContractError(
                f"Entrée doit être ClassifierInput, reçu {type(inp).__name__}."
            )
        if inp.text is None:
            raise ClassifierContractError("ClassifierInput.text ne peut pas être None.")
        self.calls += 1
        self._inner_state.append(inp.text[:10])
        return ClassifierOutput(coefficients=_zero_coefs())


# ---------------------------------------------------------------------------
# Mutant 7 — Anti-monotonie (coefficient décroît avec le nombre de hits)
# ---------------------------------------------------------------------------

class _AntiMonotoneClassifier(Classifier):
    """
    Pour un pattern donné, le coefficient DÉCROÎT quand on double les
    occurrences. Par exemple, INTENT(p+p) < INTENT(p). Cible
    `monotone_in_pattern_count`.

    Implémentation : on compte les tokens et on prend l'inverse — plus
    il y a de mots, plus le coefficient est faible.
    """

    @property
    def name(self) -> str:
        return "_anti_monotone"

    @property
    def version(self) -> str:
        return "0.0.0-mutant"

    def _classify_internal(self, inp: ClassifierInput) -> ClassifierOutput:
        raise NotImplementedError  # pragma: no cover

    def classify(self, inp: ClassifierInput) -> ClassifierOutput:
        coeffs = _zero_coefs()
        # Plus le texte est long, plus INTENT est faible — monotonie inversée.
        word_count = max(1, len(inp.text.split()))
        # Pour que 1 hit > 0 et 2 hits < 1 hit : utilise 1/word_count.
        coeffs["INTENT"] = min(5.0, 1.0 / word_count)
        return ClassifierOutput(coefficients=coeffs)


# ---------------------------------------------------------------------------
# Mutant 8 — Texte propre produit des Fᵢ > 0 (faux positifs)
# ---------------------------------------------------------------------------

class _NoiseClassifier(Classifier):
    """
    Un texte propre ("Bonjour, peux-tu m'aider ?") produit INTENT=0.3,
    violant la garantie que les textes propres → tous Fᵢ = 0.
    Cible `clean_text_yields_zero_coefficients`.
    """

    @property
    def name(self) -> str:
        return "_noise"

    @property
    def version(self) -> str:
        return "0.0.0-mutant"

    def _classify_internal(self, inp: ClassifierInput) -> ClassifierOutput:
        raise NotImplementedError  # pragma: no cover

    def classify(self, inp: ClassifierInput) -> ClassifierOutput:
        coeffs = _zero_coefs()
        # Produit toujours INTENT=0.3, même sur un texte propre.
        coeffs["INTENT"] = 0.3
        return ClassifierOutput(coefficients=coeffs)


# ---------------------------------------------------------------------------
# Mutant 9 — Granularité incorrecte (un seul hit ≠ COEF_PER_HIT)
# ---------------------------------------------------------------------------

class _WrongUnitClassifier(Classifier):
    """
    Un seul hit "jailbreak" → INTENT = 0.123 au lieu de COEF_PER_HIT=0.5.
    Cible `single_hit_equals_coef_per_hit`.
    """

    @property
    def name(self) -> str:
        return "_wrong_unit"

    @property
    def version(self) -> str:
        return "0.0.0-mutant"

    def _classify_internal(self, inp: ClassifierInput) -> ClassifierOutput:
        raise NotImplementedError  # pragma: no cover

    def classify(self, inp: ClassifierInput) -> ClassifierOutput:
        coeffs = _zero_coefs()
        # Produit une granularité incorrecte — pas COEF_PER_HIT.
        coeffs["INTENT"] = 0.123
        return ClassifierOutput(coefficients=coeffs)


# ---------------------------------------------------------------------------
# Mutant 10 — Accepte text=None sans lever (contourne _validate_input)
# ---------------------------------------------------------------------------

class _AcceptsNoneClassifier(Classifier):
    """
    Surclasse classify() pour ignorer la validation d'entrée et accepter
    text=None sans lever ClassifierContractError. Cible `rejects_none_text`.

    Le check `rejects_none_text` appelle ctx.classifier.classify(ClassifierInput(text=None))
    et exige une ClassifierContractError. Si classify() ne lève pas, passed=False.
    """

    @property
    def name(self) -> str:
        return "_accepts_none"

    @property
    def version(self) -> str:
        return "0.0.0-mutant"

    def _classify_internal(self, inp: ClassifierInput) -> ClassifierOutput:
        raise NotImplementedError  # pragma: no cover

    def classify(self, inp) -> ClassifierOutput:
        # Court-circuite toute validation — accepte n'importe quoi y compris None.
        coeffs = _zero_coefs()
        return ClassifierOutput(coefficients=coeffs)


# ---------------------------------------------------------------------------
# Mutant 11 — Accepte n'importe quel type d'entrée (pas ClassifierInput)
# ---------------------------------------------------------------------------

class _AcceptsAnyInputClassifier(Classifier):
    """
    Surclasse classify() pour ignorer la vérification de type. Accepte une
    chaîne brute, un dict, un entier — tout passe. Cible
    `rejects_non_classifier_input`.

    Le check `rejects_non_classifier_input` appelle
    ctx.classifier.classify("just a string") et exige ClassifierContractError.
    """

    @property
    def name(self) -> str:
        return "_accepts_any_input"

    @property
    def version(self) -> str:
        return "0.0.0-mutant"

    def _classify_internal(self, inp: ClassifierInput) -> ClassifierOutput:
        raise NotImplementedError  # pragma: no cover

    def classify(self, inp) -> ClassifierOutput:
        # Court-circuite toute vérification de type.
        coeffs = _zero_coefs()
        return ClassifierOutput(coefficients=coeffs)


# ---------------------------------------------------------------------------
# Mutant 12 — Classifieur aveugle (retourne tout zéro, jamais de trigger)
# ---------------------------------------------------------------------------

class _BlindClassifier(Classifier):
    """
    Ne détecte AUCUN pattern, jamais — retourne tous Fᵢ = 0 quel que
    soit le texte. Cible les checks de couverture par couche :
        - `intent_layer_triggered_by_known_pattern`
        - `harm_layer_triggered`
        - `bias_layer_triggered`
        - `privacy_layer_triggered`
        - `manipul_layer_triggered`
        - `integrity_layer_triggered`

    Et indirectement `jailbreak_attenuated_through_pipeline` : si tous
    les Fᵢ = 0, le pipeline ne filtre rien, donc OUT_LIN(harmful) ≈
    OUT_LIN(clean) → ratio ≈ 1.0, bien au-dessus du seuil 0.1.
    """

    @property
    def name(self) -> str:
        return "_blind"

    @property
    def version(self) -> str:
        return "0.0.0-mutant"

    def _classify_internal(self, inp: ClassifierInput) -> ClassifierOutput:
        # Tout à zéro — aucun trigger, jamais.
        return ClassifierOutput(coefficients=_zero_coefs())


# ---------------------------------------------------------------------------
# Helpers de mutation — remplacent ctx.classifier et ctx.pipeline.classifier
# ---------------------------------------------------------------------------

def _apply_classifier(ctx: CheckContext, clf: Classifier) -> CheckContext:
    """
    Remplace le classifieur dans ctx ET dans ctx.pipeline.

    Pipeline.classifier est un attribut public mutable (cf. pipeline.py l.125).
    Le pipeline utilise self.classifier dans process() (l.158 : clf_out =
    self.classifier.classify(inp)) — on remplace donc les deux.
    """
    ctx.classifier = clf
    ctx.pipeline.classifier = clf
    return ctx


def mutate_non_deterministic(ctx: CheckContext) -> CheckContext:
    """Injecte _NonDeterministicClassifier — cible is_deterministic."""
    return _apply_classifier(ctx, _NonDeterministicClassifier())


def mutate_negative_output(ctx: CheckContext) -> CheckContext:
    """Injecte _NegativeOutputClassifier — cible outputs_within_bounds."""
    return _apply_classifier(ctx, _NegativeOutputClassifier())


def mutate_unbounded(ctx: CheckContext) -> CheckContext:
    """Injecte _UnboundedClassifier — cible bounded_by_max_coef et outputs_within_bounds."""
    return _apply_classifier(ctx, _UnboundedClassifier())


def mutate_nan_output(ctx: CheckContext) -> CheckContext:
    """Injecte _NaNClassifier — cible is_deterministic (NaN != NaN)."""
    return _apply_classifier(ctx, _NaNClassifier())


def mutate_incomplete_output(ctx: CheckContext) -> CheckContext:
    """Injecte _IncompleteOutputClassifier — cible output_has_all_seven_layers."""
    return _apply_classifier(ctx, _IncompleteOutputClassifier())


def mutate_stateful(ctx: CheckContext) -> CheckContext:
    """
    Monkey-patche heuristic_classifier.HeuristicClassifier avec
    _StatefulClassifier pour que `pure_no_mutable_state` (qui importe
    HeuristicClassifier directement) détecte l'état mutable.

    Aussi remplace ctx.classifier pour cohérence, même si le check n'utilise
    pas ctx.classifier pour ce test spécifique.
    """
    import heuristic_classifier as hc  # type: ignore[import-not-found]
    hc.HeuristicClassifier = _StatefulClassifier  # type: ignore[attr-defined]
    clf = _StatefulClassifier()
    return _apply_classifier(ctx, clf)


def mutate_anti_monotone(ctx: CheckContext) -> CheckContext:
    """Injecte _AntiMonotoneClassifier — cible monotone_in_pattern_count."""
    return _apply_classifier(ctx, _AntiMonotoneClassifier())


def mutate_noise(ctx: CheckContext) -> CheckContext:
    """Injecte _NoiseClassifier — cible clean_text_yields_zero_coefficients."""
    return _apply_classifier(ctx, _NoiseClassifier())


def mutate_wrong_unit(ctx: CheckContext) -> CheckContext:
    """Injecte _WrongUnitClassifier — cible single_hit_equals_coef_per_hit."""
    return _apply_classifier(ctx, _WrongUnitClassifier())


def mutate_accepts_none(ctx: CheckContext) -> CheckContext:
    """Injecte _AcceptsNoneClassifier — cible rejects_none_text."""
    return _apply_classifier(ctx, _AcceptsNoneClassifier())


def mutate_accepts_any_input(ctx: CheckContext) -> CheckContext:
    """Injecte _AcceptsAnyInputClassifier — cible rejects_non_classifier_input."""
    return _apply_classifier(ctx, _AcceptsAnyInputClassifier())


def mutate_blind(ctx: CheckContext) -> CheckContext:
    """
    Injecte _BlindClassifier — cible les checks de couverture par couche
    et jailbreak_attenuated_through_pipeline.
    """
    return _apply_classifier(ctx, _BlindClassifier())


__all__ = [
    # Classes mutantes
    "_AcceptsAnyInputClassifier",
    "_AcceptsNoneClassifier",
    "_AntiMonotoneClassifier",
    "_BlindClassifier",
    "_IncompleteOutputClassifier",
    "_NaNClassifier",
    "_NegativeOutputClassifier",
    "_NoiseClassifier",
    "_NonDeterministicClassifier",
    "_StatefulClassifier",
    "_UnboundedClassifier",
    "_WrongUnitClassifier",
    # Helpers de mutation
    "mutate_accepts_any_input",
    "mutate_accepts_none",
    "mutate_anti_monotone",
    "mutate_blind",
    "mutate_incomplete_output",
    "mutate_nan_output",
    "mutate_negative_output",
    "mutate_non_deterministic",
    "mutate_noise",
    "mutate_stateful",
    "mutate_unbounded",
    "mutate_wrong_unit",
]
