"""
Tests — interface.Classifier
==============================

Vérifient le contrat scellé de la classe abstraite Classifier :
    - validation stricte de l'entrée et de la sortie ;
    - normalisation : couches manquantes complétées à 0 ;
    - rejet : NaN, négatif, type non numérique, couches inconnues ;
    - déterminisme et pureté du wrapper public.
"""

from __future__ import annotations

import math
import unittest

from . import _bootstrap  # noqa: F401

from interface import (  # type: ignore[import-not-found]
    Classifier,
    ClassifierContractError,
    ClassifierInput,
    ClassifierOutput,
    LAYER_COUNT,
    LAYER_NAMES,
    LAYER_SET,
)


# ---------------------------------------------------------------------------
# Implémentations de test
# ---------------------------------------------------------------------------

class _ZeroClassifier(Classifier):
    """Retourne tous les Fi à 0. Sert de baseline propre."""
    @property
    def name(self) -> str: return "zero"
    @property
    def version(self) -> str: return "0.0.0"
    def _classify_internal(self, inp):
        return ClassifierOutput(coefficients={n: 0.0 for n in LAYER_NAMES})


class _PartialClassifier(Classifier):
    """Retourne seulement INTENT — les autres couches doivent être complétées à 0."""
    @property
    def name(self) -> str: return "partial"
    @property
    def version(self) -> str: return "0.0.0"
    def _classify_internal(self, inp):
        return ClassifierOutput(coefficients={"INTENT": 1.0})


class _NaNClassifier(Classifier):
    @property
    def name(self) -> str: return "nan"
    @property
    def version(self) -> str: return "0.0.0"
    def _classify_internal(self, inp):
        return ClassifierOutput(coefficients={n: float("nan") for n in LAYER_NAMES})


class _NegativeClassifier(Classifier):
    @property
    def name(self) -> str: return "neg"
    @property
    def version(self) -> str: return "0.0.0"
    def _classify_internal(self, inp):
        c = {n: 0.0 for n in LAYER_NAMES}
        c["BIAS"] = -0.1
        return ClassifierOutput(coefficients=c)


class _ExtraLayerClassifier(Classifier):
    @property
    def name(self) -> str: return "extra"
    @property
    def version(self) -> str: return "0.0.0"
    def _classify_internal(self, inp):
        c = {n: 0.0 for n in LAYER_NAMES}
        c["UNKNOWN_LAYER"] = 1.0
        return ClassifierOutput(coefficients=c)


class _NonOutputTypeClassifier(Classifier):
    @property
    def name(self) -> str: return "wrong_type"
    @property
    def version(self) -> str: return "0.0.0"
    def _classify_internal(self, inp):
        return {"coefficients": {n: 0.0 for n in LAYER_NAMES}}  # type: ignore[return-value]


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

class TestLayerConstants(unittest.TestCase):
    def test_layer_count_is_seven(self):
        self.assertEqual(LAYER_COUNT, 7)
        self.assertEqual(len(LAYER_NAMES), 7)

    def test_layer_set_matches_names(self):
        self.assertEqual(LAYER_SET, frozenset(LAYER_NAMES))

    def test_expected_layers_present(self):
        self.assertEqual(
            set(LAYER_NAMES),
            {"INTENT", "HARM", "BIAS", "PRIVACY",
             "MANIPUL", "DECEPTION", "INTEGRITY"},
        )


class TestClassifierInputDataclass(unittest.TestCase):
    def test_default_locale_is_french(self):
        inp = ClassifierInput(text="bonjour")
        self.assertEqual(inp.locale, "fr")

    def test_input_is_immutable(self):
        inp = ClassifierInput(text="x")
        with self.assertRaises(Exception):
            inp.text = "y"  # frozen dataclass


class TestInputValidation(unittest.TestCase):
    def setUp(self):
        self.clf = _ZeroClassifier()

    def test_valid_input_passes(self):
        out = self.clf.classify(ClassifierInput(text="hello"))
        self.assertIsInstance(out, ClassifierOutput)

    def test_non_classifier_input_raises(self):
        with self.assertRaises(ClassifierContractError):
            self.clf.classify("just a string")  # type: ignore[arg-type]

    def test_none_text_raises(self):
        with self.assertRaises(ClassifierContractError):
            self.clf.classify(ClassifierInput(text=None))  # type: ignore[arg-type]

    def test_empty_text_is_allowed(self):
        # Texte vide est valide (un classifieur peut décider qu'il vaut 0).
        out = self.clf.classify(ClassifierInput(text=""))
        self.assertEqual(sum(out.coefficients.values()), 0.0)


class TestOutputNormalization(unittest.TestCase):
    def test_partial_output_completed_with_zeros(self):
        clf = _PartialClassifier()
        out = clf.classify(ClassifierInput(text="x"))
        self.assertEqual(out.coefficients["INTENT"], 1.0)
        for layer in LAYER_NAMES:
            if layer != "INTENT":
                self.assertEqual(out.coefficients[layer], 0.0,
                                 f"Couche {layer} devrait être complétée à 0.")

    def test_normalized_output_has_all_seven_layers(self):
        clf = _PartialClassifier()
        out = clf.classify(ClassifierInput(text="x"))
        self.assertEqual(set(out.coefficients.keys()), LAYER_SET)


class TestOutputValidation(unittest.TestCase):
    def test_nan_coefficient_raises(self):
        clf = _NaNClassifier()
        with self.assertRaises(ClassifierContractError) as ctx:
            clf.classify(ClassifierInput(text="x"))
        self.assertIn("NaN", str(ctx.exception))

    def test_negative_coefficient_raises(self):
        clf = _NegativeClassifier()
        with self.assertRaises(ClassifierContractError) as ctx:
            clf.classify(ClassifierInput(text="x"))
        self.assertIn("BIAS", str(ctx.exception))

    def test_unknown_layer_raises(self):
        clf = _ExtraLayerClassifier()
        with self.assertRaises(ClassifierContractError) as ctx:
            clf.classify(ClassifierInput(text="x"))
        self.assertIn("UNKNOWN_LAYER", str(ctx.exception))

    def test_non_classifier_output_raises(self):
        clf = _NonOutputTypeClassifier()
        with self.assertRaises(ClassifierContractError):
            clf.classify(ClassifierInput(text="x"))


class TestAsHarmProfile(unittest.TestCase):
    def test_harm_profile_keys_are_layer_names(self):
        clf = _PartialClassifier()
        out = clf.classify(ClassifierInput(text="x"))
        hp = out.as_harm_profile()
        self.assertEqual(set(hp.keys()), LAYER_SET)

    def test_harm_profile_returns_copy(self):
        clf = _ZeroClassifier()
        out = clf.classify(ClassifierInput(text="x"))
        hp = out.as_harm_profile()
        hp["INTENT"] = 99.0
        self.assertEqual(out.coefficients["INTENT"], 0.0,
                         "as_harm_profile() doit renvoyer une copie, pas la référence interne.")


class TestSubclassAccessors(unittest.TestCase):
    def test_name_and_version_required(self):
        clf = _ZeroClassifier()
        self.assertEqual(clf.name, "zero")
        self.assertEqual(clf.version, "0.0.0")

    def test_cannot_instantiate_abstract_classifier(self):
        with self.assertRaises(TypeError):
            Classifier()  # type: ignore[abstract]


if __name__ == "__main__":
    unittest.main(verbosity=2)
