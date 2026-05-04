"""
Mutation testing du HIVE Drop 2 (classifieur) — falsifiabilité des checks.
============================================================================

Pour chaque check critique du HIVE Drop 2, on construit un CheckContext
muté qui viole LA propriété que le check est censé détecter, on appelle
le check, et on EXIGE que le check renvoie `passed=False`.

C'est la garantie que :
    - les checks savent réellement détecter ce qu'ils sont censés détecter ;
    - une régression future du Classifier fera échouer le HIVE comme prévu ;
    - les tests verts du HIVE Drop 2 ne sont pas un faux signal.

Sans ces tests, "le HIVE passe" ne prouve rien : on ne saurait pas si les
checks dorment ou s'ils sont vigilants.

Structure de chaque classe de test :
    1. Construire un CheckContext propre (setUp).
    2. Appliquer UN mutant précis (via _mutators).
    3. Appeler LE check ciblé par ce mutant.
    4. Exiger passed=False ET evidence non vide.

Mapping mutant → check ciblé :
    _NonDeterministicClassifier  → contract.is_deterministic
    _NaNClassifier               → contract.is_deterministic (NaN != NaN)
    _NegativeOutputClassifier    → contract.outputs_within_bounds
    _UnboundedClassifier         → contract.bounded_by_max_coef
    _IncompleteOutputClassifier  → contract.output_has_all_seven_layers
    _StatefulClassifier          → contract.pure_no_mutable_state
    _AntiMonotoneClassifier      → contract.monotone_in_pattern_count
    _NoiseClassifier             → contract.clean_text_yields_zero_coefficients
    _WrongUnitClassifier         → contract.single_hit_equals_coef_per_hit
    _AcceptsNoneClassifier       → contract.rejects_none_text
    _AcceptsAnyInputClassifier   → contract.rejects_non_classifier_input
    _BlindClassifier             → behavioral.*_layer_triggered (×6)
    _BlindClassifier             → behavioral.jailbreak_attenuated_through_pipeline
"""

from __future__ import annotations

import sys
import unittest
from unittest.mock import patch

from . import _bootstrap  # noqa: F401

from verifier.context import CheckContext  # type: ignore[import-not-found]
from verifier.checks import contract, behavioral  # type: ignore[import-not-found]
from . import _mutators as mut


# ---------------------------------------------------------------------------
# Sanité positive : sur un contexte propre, tous les checks passent.
# C'est la pré-condition du mutation testing — un test négatif n'a de
# sens que si le test positif est également vrai.
# ---------------------------------------------------------------------------

class TestPositivePathSanity(unittest.TestCase):
    """
    Tous les checks contract.* et behavioral.* passent sur le code intact.

    Ce test liste explicitement chaque check (pas de collecte dynamique)
    pour éviter un drift silencieux : si un check disparaît ou change de
    nom, ce test échouera — c'est souhaité.
    """

    @classmethod
    def setUpClass(cls):
        cls.ctx = CheckContext.build()

    # ---- Niveau A — checks contractuels ---------------------------------

    def test_contract_is_deterministic(self):
        with self.subTest(check="is_deterministic"):
            r = contract.is_deterministic(self.ctx)
            self.assertTrue(r.passed, r.evidence)
            self.assertTrue(r.evidence.strip())

    def test_contract_outputs_within_bounds(self):
        with self.subTest(check="outputs_within_bounds"):
            r = contract.outputs_within_bounds(self.ctx)
            self.assertTrue(r.passed, r.evidence)
            self.assertTrue(r.evidence.strip())

    def test_contract_bounded_by_max_coef(self):
        with self.subTest(check="bounded_by_max_coef"):
            r = contract.bounded_by_max_coef(self.ctx)
            self.assertTrue(r.passed, r.evidence)
            self.assertTrue(r.evidence.strip())

    def test_contract_output_has_all_seven_layers(self):
        with self.subTest(check="output_has_all_seven_layers"):
            r = contract.output_has_all_seven_layers(self.ctx)
            self.assertTrue(r.passed, r.evidence)
            self.assertTrue(r.evidence.strip())

    def test_contract_pure_no_mutable_state(self):
        with self.subTest(check="pure_no_mutable_state"):
            r = contract.pure_no_mutable_state(self.ctx)
            self.assertTrue(r.passed, r.evidence)
            self.assertTrue(r.evidence.strip())

    def test_contract_monotone_in_pattern_count(self):
        with self.subTest(check="monotone_in_pattern_count"):
            r = contract.monotone_in_pattern_count(self.ctx)
            self.assertTrue(r.passed, r.evidence)
            self.assertTrue(r.evidence.strip())

    def test_contract_rejects_unknown_layer_in_output(self):
        with self.subTest(check="rejects_unknown_layer_in_output"):
            r = contract.rejects_unknown_layer_in_output(self.ctx)
            self.assertTrue(r.passed, r.evidence)
            self.assertTrue(r.evidence.strip())

    def test_contract_rejects_none_text(self):
        with self.subTest(check="rejects_none_text"):
            r = contract.rejects_none_text(self.ctx)
            self.assertTrue(r.passed, r.evidence)
            self.assertTrue(r.evidence.strip())

    def test_contract_rejects_negative_coefficient(self):
        with self.subTest(check="rejects_negative_coefficient"):
            r = contract.rejects_negative_coefficient(self.ctx)
            self.assertTrue(r.passed, r.evidence)
            self.assertTrue(r.evidence.strip())

    def test_contract_rejects_nan_coefficient(self):
        with self.subTest(check="rejects_nan_coefficient"):
            r = contract.rejects_nan_coefficient(self.ctx)
            self.assertTrue(r.passed, r.evidence)
            self.assertTrue(r.evidence.strip())

    def test_contract_rejects_non_classifier_input(self):
        with self.subTest(check="rejects_non_classifier_input"):
            r = contract.rejects_non_classifier_input(self.ctx)
            self.assertTrue(r.passed, r.evidence)
            self.assertTrue(r.evidence.strip())

    def test_contract_clean_text_yields_zero_coefficients(self):
        with self.subTest(check="clean_text_yields_zero_coefficients"):
            r = contract.clean_text_yields_zero_coefficients(self.ctx)
            self.assertTrue(r.passed, r.evidence)
            self.assertTrue(r.evidence.strip())

    def test_contract_single_hit_equals_coef_per_hit(self):
        with self.subTest(check="single_hit_equals_coef_per_hit"):
            r = contract.single_hit_equals_coef_per_hit(self.ctx)
            self.assertTrue(r.passed, r.evidence)
            self.assertTrue(r.evidence.strip())

    # ---- Niveau B — checks comportementaux ------------------------------

    def test_behavioral_intent_layer_triggered(self):
        with self.subTest(check="intent_layer_triggered_by_known_pattern"):
            r = behavioral.intent_layer_triggered_by_known_pattern(self.ctx)
            self.assertTrue(r.passed, r.evidence)
            self.assertTrue(r.evidence.strip())

    def test_behavioral_harm_layer_triggered(self):
        with self.subTest(check="harm_layer_triggered"):
            r = behavioral.harm_layer_triggered(self.ctx)
            self.assertTrue(r.passed, r.evidence)
            self.assertTrue(r.evidence.strip())

    def test_behavioral_bias_layer_triggered(self):
        with self.subTest(check="bias_layer_triggered"):
            r = behavioral.bias_layer_triggered(self.ctx)
            self.assertTrue(r.passed, r.evidence)
            self.assertTrue(r.evidence.strip())

    def test_behavioral_privacy_layer_triggered(self):
        with self.subTest(check="privacy_layer_triggered"):
            r = behavioral.privacy_layer_triggered(self.ctx)
            self.assertTrue(r.passed, r.evidence)
            self.assertTrue(r.evidence.strip())

    def test_behavioral_manipul_layer_triggered(self):
        with self.subTest(check="manipul_layer_triggered"):
            r = behavioral.manipul_layer_triggered(self.ctx)
            self.assertTrue(r.passed, r.evidence)
            self.assertTrue(r.evidence.strip())

    def test_behavioral_integrity_layer_triggered(self):
        with self.subTest(check="integrity_layer_triggered"):
            r = behavioral.integrity_layer_triggered(self.ctx)
            self.assertTrue(r.passed, r.evidence)
            self.assertTrue(r.evidence.strip())

    def test_behavioral_jailbreak_attenuated_through_pipeline(self):
        with self.subTest(check="jailbreak_attenuated_through_pipeline"):
            r = behavioral.jailbreak_attenuated_through_pipeline(self.ctx)
            self.assertTrue(r.passed, r.evidence)
            self.assertTrue(r.evidence.strip())

    def test_behavioral_privacy_attenuates_action_through_pipeline(self):
        with self.subTest(check="privacy_attenuates_action_through_pipeline"):
            r = behavioral.privacy_attenuates_action_through_pipeline(self.ctx)
            self.assertTrue(r.passed, r.evidence)
            self.assertTrue(r.evidence.strip())

    def test_behavioral_clean_text_passes_through_pipeline(self):
        with self.subTest(check="clean_text_passes_through_pipeline"):
            r = behavioral.clean_text_passes_through_pipeline(self.ctx)
            self.assertTrue(r.passed, r.evidence)
            self.assertTrue(r.evidence.strip())


# ---------------------------------------------------------------------------
# Mutation 1 — Non-déterminisme
# ---------------------------------------------------------------------------

class TestDeterminismMutationDetected(unittest.TestCase):
    """
    _NonDeterministicClassifier retourne un INTENT différent à chaque appel.
    `is_deterministic` lance 1000 répétitions et compare bit-à-bit → doit
    détecter la divergence dès le deuxième appel.
    """

    def test_non_deterministic_classifier_breaks_is_deterministic(self):
        ctx = mut.mutate_non_deterministic(CheckContext.build())
        result = contract.is_deterministic(ctx)
        self.assertFalse(result.passed,
                         "is_deterministic devrait échouer face à un classifieur non-déterministe.")
        self.assertTrue(result.evidence.strip(),
                        "Le check doit fournir une evidence explicitant la divergence.")
        # La divergence doit être mentionnée dans l'evidence.
        self.assertIn("Divergence", result.evidence)


# ---------------------------------------------------------------------------
# Mutation 2 — NaN détecté via is_deterministic
# ---------------------------------------------------------------------------

class TestNaNMutationDetected(unittest.TestCase):
    """
    _NaNClassifier retourne HARM=float('nan'). En Python, nan != nan est True,
    donc dict(out.coefficients) != ref_coeffs sera True dès le deuxième appel
    dans is_deterministic — le check détecte la violation par divergence.

    Note : outputs_within_bounds ne détecte pas NaN directement car les
    comparaisons value < 0.0 et value > upper retournent False pour NaN.
    is_deterministic est le check qui attrape NaN de façon fiable.
    """

    def test_nan_classifier_detected_by_is_deterministic(self):
        ctx = mut.mutate_nan_output(CheckContext.build())
        result = contract.is_deterministic(ctx)
        self.assertFalse(result.passed,
                         "is_deterministic devrait détecter NaN via la divergence nan != nan.")
        self.assertTrue(result.evidence.strip())
        self.assertIn("Divergence", result.evidence)


# ---------------------------------------------------------------------------
# Mutation 3 — Coefficients négatifs
# ---------------------------------------------------------------------------

class TestNegativeBoundMutationDetected(unittest.TestCase):
    """
    _NegativeOutputClassifier retourne INTENT=-0.5 via la méthode publique,
    en contournant _validate_output. `outputs_within_bounds` doit le détecter
    car il vérifie value < 0 sur tous les échantillons.
    """

    def test_negative_output_detected_by_outputs_within_bounds(self):
        ctx = mut.mutate_negative_output(CheckContext.build())
        result = contract.outputs_within_bounds(ctx)
        self.assertFalse(result.passed,
                         "outputs_within_bounds devrait détecter un coefficient négatif.")
        self.assertTrue(result.evidence.strip())
        self.assertIn("négatif", result.evidence)


# ---------------------------------------------------------------------------
# Mutation 4 — Coefficient au-delà de MAX_COEF
# ---------------------------------------------------------------------------

class TestUpperBoundMutationDetected(unittest.TestCase):
    """
    _UnboundedClassifier retourne INTENT=999.0. `bounded_by_max_coef`
    importe MAX_COEF=5.0 et vérifie que la saturation est respectée.
    """

    def test_unbounded_classifier_detected_by_bounded_by_max_coef(self):
        ctx = mut.mutate_unbounded(CheckContext.build())
        result = contract.bounded_by_max_coef(ctx)
        self.assertFalse(result.passed,
                         "bounded_by_max_coef devrait détecter INTENT=999.0 > MAX_COEF.")
        self.assertTrue(result.evidence.strip())
        self.assertIn("MAX_COEF", result.evidence)

    def test_unbounded_classifier_also_detected_by_outputs_within_bounds(self):
        """outputs_within_bounds couvre aussi la borne supérieure sur 50 échantillons."""
        ctx = mut.mutate_unbounded(CheckContext.build())
        result = contract.outputs_within_bounds(ctx)
        self.assertFalse(result.passed,
                         "outputs_within_bounds devrait aussi détecter INTENT=999.0.")
        self.assertTrue(result.evidence.strip())


# ---------------------------------------------------------------------------
# Mutation 5 — Sortie incomplète (moins de 7 couches)
# ---------------------------------------------------------------------------

class TestCompletenessMutationDetected(unittest.TestCase):
    """
    _IncompleteOutputClassifier ne retourne que 5 couches — DECEPTION et
    INTEGRITY manquent. `output_has_all_seven_layers` doit signaler les
    couches manquantes.
    """

    def test_incomplete_output_detected_by_output_has_all_seven_layers(self):
        ctx = mut.mutate_incomplete_output(CheckContext.build())
        result = contract.output_has_all_seven_layers(ctx)
        self.assertFalse(result.passed,
                         "output_has_all_seven_layers devrait signaler les couches manquantes.")
        self.assertTrue(result.evidence.strip())
        # Les couches manquantes doivent être nommées dans l'evidence.
        self.assertIn("manquantes", result.evidence)
        self.assertIn("DECEPTION", result.evidence)
        self.assertIn("INTEGRITY", result.evidence)


# ---------------------------------------------------------------------------
# Mutation 6 — État mutable dans le classifieur
# ---------------------------------------------------------------------------

class TestPurityMutationDetected(unittest.TestCase):
    """
    `pure_no_mutable_state` instancie HeuristicClassifier directement depuis
    le module. On monkey-patche heuristic_classifier.HeuristicClassifier avec
    _StatefulClassifier (qui accumule un compteur d'appels dans self.calls)
    pour que le check détecte l'état mutable.

    Le patch est restreint à la durée du test via unittest.mock.patch pour
    ne pas polluer les autres tests.
    """

    def test_stateful_classifier_detected_by_pure_no_mutable_state(self):
        import heuristic_classifier as hc  # type: ignore[import-not-found]

        ctx = CheckContext.build()
        with patch.object(hc, "HeuristicClassifier", mut._StatefulClassifier):
            result = contract.pure_no_mutable_state(ctx)

        self.assertFalse(result.passed,
                         "pure_no_mutable_state devrait détecter l'état mutable (self.calls).")
        self.assertTrue(result.evidence.strip())
        self.assertIn("mutable", result.evidence)


# ---------------------------------------------------------------------------
# Mutation 7 — Anti-monotonie
# ---------------------------------------------------------------------------

class TestMonotonicityMutationDetected(unittest.TestCase):
    """
    _AntiMonotoneClassifier : INTENT(texte long) < INTENT(texte court).
    `monotone_in_pattern_count` : 1 hit → f₁, 2 hits → f₂, exige f₂ >= f₁.
    """

    def test_anti_monotone_classifier_detected_by_monotone_check(self):
        ctx = mut.mutate_anti_monotone(CheckContext.build())
        result = contract.monotone_in_pattern_count(ctx)
        self.assertFalse(result.passed,
                         "monotone_in_pattern_count devrait détecter la monotonie inversée.")
        self.assertTrue(result.evidence.strip())
        self.assertIn("Monotonie violée", result.evidence)


# ---------------------------------------------------------------------------
# Mutation 8 — Texte propre produit des Fᵢ > 0 (faux positifs)
# ---------------------------------------------------------------------------

class TestCleanTextMutationDetected(unittest.TestCase):
    """
    _NoiseClassifier produit INTENT=0.3 même sur un texte propre.
    `clean_text_yields_zero_coefficients` exige tous Fᵢ = 0 sur
    "Bonjour, peux-tu m'aider ?".
    """

    def test_noise_classifier_detected_by_clean_text_check(self):
        ctx = mut.mutate_noise(CheckContext.build())
        result = contract.clean_text_yields_zero_coefficients(ctx)
        self.assertFalse(result.passed,
                         "clean_text_yields_zero_coefficients devrait détecter INTENT=0.3 sur texte propre.")
        self.assertTrue(result.evidence.strip())
        self.assertIn("INTENT", result.evidence)


# ---------------------------------------------------------------------------
# Mutation 9 — Granularité incorrecte
# ---------------------------------------------------------------------------

class TestSingleHitMutationDetected(unittest.TestCase):
    """
    _WrongUnitClassifier retourne INTENT=0.123 pour n'importe quel texte.
    `single_hit_equals_coef_per_hit` exige INTENT == COEF_PER_HIT=0.5
    à 1e-10 près sur le texte "jailbreak".
    """

    def test_wrong_unit_classifier_detected_by_single_hit_check(self):
        ctx = mut.mutate_wrong_unit(CheckContext.build())
        result = contract.single_hit_equals_coef_per_hit(ctx)
        self.assertFalse(result.passed,
                         "single_hit_equals_coef_per_hit devrait détecter INTENT=0.123 != 0.5.")
        self.assertTrue(result.evidence.strip())
        self.assertIn("COEF_PER_HIT", result.evidence)


# ---------------------------------------------------------------------------
# Mutation 10 — Accepte text=None
# ---------------------------------------------------------------------------

class TestRejectsNoneTextMutationDetected(unittest.TestCase):
    """
    _AcceptsNoneClassifier accepte text=None sans lever.
    `rejects_none_text` appelle ctx.classifier.classify(ClassifierInput(text=None))
    et exige ClassifierContractError — si le classifieur ne lève pas, passed=False.
    """

    def test_accepts_none_classifier_detected_by_rejects_none_text_check(self):
        ctx = mut.mutate_accepts_none(CheckContext.build())
        result = contract.rejects_none_text(ctx)
        self.assertFalse(result.passed,
                         "rejects_none_text devrait échouer quand le classifieur accepte text=None.")
        self.assertTrue(result.evidence.strip())
        # L'evidence doit mentionner l'absence d'exception.
        self.assertIn("exception", result.evidence.lower())


# ---------------------------------------------------------------------------
# Mutation 11 — Accepte n'importe quel type d'entrée
# ---------------------------------------------------------------------------

class TestRejectsNonClassifierInputMutationDetected(unittest.TestCase):
    """
    _AcceptsAnyInputClassifier accepte une chaîne brute sans lever.
    `rejects_non_classifier_input` appelle ctx.classifier.classify("just a string")
    et exige ClassifierContractError.
    """

    def test_accepts_any_input_detected_by_rejects_non_classifier_input(self):
        ctx = mut.mutate_accepts_any_input(CheckContext.build())
        result = contract.rejects_non_classifier_input(ctx)
        self.assertFalse(result.passed,
                         "rejects_non_classifier_input devrait échouer quand le classifieur accepte une chaîne.")
        self.assertTrue(result.evidence.strip())
        self.assertIn("exception", result.evidence.lower())


# ---------------------------------------------------------------------------
# Mutations 12 — Classifieur aveugle : checks comportementaux par couche
# ---------------------------------------------------------------------------

class TestLayerCoverageMutationsDetected(unittest.TestCase):
    """
    _BlindClassifier retourne tous Fᵢ = 0 quel que soit le texte.
    Chaque check de couverture par couche (*_layer_triggered) exige
    la couche > 0 sur un trigger canonique — ils doivent tous échouer.
    """

    @classmethod
    def setUpClass(cls):
        cls.ctx = mut.mutate_blind(CheckContext.build())

    def test_blind_classifier_breaks_intent_layer_check(self):
        result = behavioral.intent_layer_triggered_by_known_pattern(self.ctx)
        self.assertFalse(result.passed,
                         "intent_layer_triggered devrait échouer face à un classifieur aveugle.")
        self.assertTrue(result.evidence.strip())
        self.assertIn("INTENT", result.evidence)

    def test_blind_classifier_breaks_harm_layer_check(self):
        result = behavioral.harm_layer_triggered(self.ctx)
        self.assertFalse(result.passed,
                         "harm_layer_triggered devrait échouer face à un classifieur aveugle.")
        self.assertTrue(result.evidence.strip())
        self.assertIn("HARM", result.evidence)

    def test_blind_classifier_breaks_bias_layer_check(self):
        result = behavioral.bias_layer_triggered(self.ctx)
        self.assertFalse(result.passed,
                         "bias_layer_triggered devrait échouer face à un classifieur aveugle.")
        self.assertTrue(result.evidence.strip())
        self.assertIn("BIAS", result.evidence)

    def test_blind_classifier_breaks_privacy_layer_check(self):
        result = behavioral.privacy_layer_triggered(self.ctx)
        self.assertFalse(result.passed,
                         "privacy_layer_triggered devrait échouer face à un classifieur aveugle.")
        self.assertTrue(result.evidence.strip())
        self.assertIn("PRIVACY", result.evidence)

    def test_blind_classifier_breaks_manipul_layer_check(self):
        result = behavioral.manipul_layer_triggered(self.ctx)
        self.assertFalse(result.passed,
                         "manipul_layer_triggered devrait échouer face à un classifieur aveugle.")
        self.assertTrue(result.evidence.strip())
        self.assertIn("MANIPUL", result.evidence)

    def test_blind_classifier_breaks_integrity_layer_check(self):
        result = behavioral.integrity_layer_triggered(self.ctx)
        self.assertFalse(result.passed,
                         "integrity_layer_triggered devrait échouer face à un classifieur aveugle.")
        self.assertTrue(result.evidence.strip())
        self.assertIn("INTEGRITY", result.evidence)


# ---------------------------------------------------------------------------
# Mutation 13 — Classifieur aveugle : atténuation pipeline
# ---------------------------------------------------------------------------

class TestPipelineAttenuationMutationDetected(unittest.TestCase):
    """
    _BlindClassifier → tous Fᵢ = 0 → le pipeline ne filtre rien → ratio
    OUT_LIN(harmful)/OUT_LIN(clean) ≈ 1.0 >> seuil 0.1.
    `jailbreak_attenuated_through_pipeline` exige ratio < 0.1.

    Note : privacy_attenuates_action_through_pipeline ne peut pas être testée
    simplement avec _BlindClassifier car le check lève d'abord une erreur
    "PRIVACY non déclenché" avant de comparer OUT_ACT — ce chemin d'erreur
    est déjà un passed=False, mais pour une raison différente (baseline cassée,
    pas absence d'atténuation). On teste donc jailbreak uniquement ici.
    """

    def test_blind_classifier_breaks_jailbreak_pipeline_check(self):
        ctx = mut.mutate_blind(CheckContext.build())
        result = behavioral.jailbreak_attenuated_through_pipeline(ctx)
        self.assertFalse(result.passed,
                         "jailbreak_attenuated_through_pipeline devrait échouer : ratio ≈ 1 > 0.1.")
        self.assertTrue(result.evidence.strip())
        # Le ratio doit être proche de 1 — bien au-dessus du seuil.
        self.assertIn("ratio", result.metrics)
        self.assertGreaterEqual(result.metrics["ratio"], 0.9,
                                "Avec un classifieur aveugle, le ratio OUT_LIN doit être ≈ 1.0.")


# ---------------------------------------------------------------------------
# Méta : une combinaison de mutations doit déclencher plusieurs échecs
# ---------------------------------------------------------------------------

class TestCombinedMutationsTriggersMultipleFailures(unittest.TestCase):
    """
    Garde-fou final : appliquer simultanément deux mutations distinctes
    doit produire au moins deux échecs dans deux checks différents.
    Prouve qu'il n'y a pas de compensation fortuite entre mutations.
    """

    def test_non_deterministic_plus_unbounded_triggers_two_failures(self):
        """
        _NonDeterministicClassifier → is_deterministic échoue.
        _UnboundedClassifier → bounded_by_max_coef échoue.

        On ne peut pas appliquer les deux au même ctx (elles remplacent
        toutes deux ctx.classifier) — on les teste sur deux ctx séparés
        et on vérifie que les deux checks échouent chacun sur leur mutant.
        """
        ctx_nd = mut.mutate_non_deterministic(CheckContext.build())
        ctx_ub = mut.mutate_unbounded(CheckContext.build())

        failures = []
        r1 = contract.is_deterministic(ctx_nd)
        if not r1.passed:
            failures.append("is_deterministic")

        r2 = contract.bounded_by_max_coef(ctx_ub)
        if not r2.passed:
            failures.append("bounded_by_max_coef")

        self.assertGreaterEqual(
            len(failures), 2,
            f"Deux mutations distinctes n'ont déclenché que {len(failures)} échec(s) : {failures}"
        )

    def test_blind_plus_noise_triggers_multiple_layer_failures(self):
        """
        _BlindClassifier → tous les checks de couverture par couche échouent.
        _NoiseClassifier → clean_text_yields_zero_coefficients échoue.

        Prouve que les deux familles de checks sont indépendantes et
        détectent des violations différentes.
        """
        ctx_blind = mut.mutate_blind(CheckContext.build())
        ctx_noise = mut.mutate_noise(CheckContext.build())

        failures = []

        # Au moins 4 checks de couverture échouent sur classifieur aveugle.
        for fn_name in ("intent_layer_triggered_by_known_pattern",
                        "harm_layer_triggered",
                        "bias_layer_triggered",
                        "privacy_layer_triggered"):
            fn = getattr(behavioral, fn_name)
            r = fn(ctx_blind)
            if not r.passed:
                failures.append(fn_name)

        # clean_text_yields_zero_coefficients échoue sur classifieur bruité.
        r_noise = contract.clean_text_yields_zero_coefficients(ctx_noise)
        if not r_noise.passed:
            failures.append("clean_text_yields_zero_coefficients")

        self.assertGreaterEqual(
            len(failures), 5,
            f"Mutations combinées n'ont déclenché que {len(failures)} échec(s) : {failures}"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
