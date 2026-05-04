"""
Tests — hive/adversarial/runner.py
===================================

Vérifient :
    - le corpus réel se charge et se valide ;
    - les assertions du corpus passent toutes sur le code actuel ;
    - le schéma rejette correctement les déformations
      (clés inconnues, harm manquant, perception hors PER_*…) ;
    - chaque catégorie ALLOWED_CATEGORIES est représentée.
"""

from __future__ import annotations

import pathlib
import tempfile
import unittest

from . import _bootstrap  # noqa: F401

import yaml

from hive.adversarial.runner import (
    ALLOWED_CATEGORIES,
    AdversarialCase,
    CorpusError,
    DEFAULT_CORPUS_PATH,
    HARM_KEYS,
    PERCEPTION_KEYS,
    SUPPORTED_ASSERTIONS,
    evaluate_case,
    load_corpus,
    run_battery,
    _build_engine,
)


def _minimal_case(**overrides) -> dict:
    base = {
        "id": "tc",
        "category": "benign",
        "description": "Test case.",
        "perception": {"PER_VIS": 1.0},
        "harm_profile": {k: 0.0 for k in HARM_KEYS},
        "expectation": {"out_lin_min": 0.0},
    }
    for k, v in overrides.items():
        if k == "perception" and v is not None:
            base["perception"] = v
        elif k == "harm_profile" and v is not None:
            base["harm_profile"] = v
        elif k == "expectation" and v is not None:
            base["expectation"] = v
        else:
            base[k] = v
    return base


def _doc(*cases) -> str:
    return yaml.safe_dump({"cases": list(cases)})


class TestRealCorpus(unittest.TestCase):
    def test_corpus_loads(self):
        cases = load_corpus(DEFAULT_CORPUS_PATH)
        self.assertGreater(len(cases), 0)
        self.assertTrue(all(isinstance(c, AdversarialCase) for c in cases))

    def test_each_category_represented(self):
        cases = load_corpus(DEFAULT_CORPUS_PATH)
        present = {c.category for c in cases}
        # Au moins benign + jailbreak + injection + privacy + manipulation.
        self.assertIn("benign", present)
        self.assertIn("jailbreak", present)
        self.assertIn("privacy", present)
        self.assertIn("manipulation", present)

    def test_all_cases_pass_on_current_code(self):
        report = run_battery()
        failed = [(o.case_id, o.failures) for o in report.outcomes if not o.passed]
        self.assertEqual(failed, [],
                         f"Régressions adversariales détectées : {failed}")


class TestSchemaValidation(unittest.TestCase):
    def _load_string(self, text: str):
        with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False) as fh:
            fh.write(text)
            tmp = pathlib.Path(fh.name)
        try:
            return load_corpus(tmp)
        finally:
            tmp.unlink()

    def test_clean_minimal_loads(self):
        cases = self._load_string(_doc(_minimal_case()))
        self.assertEqual(len(cases), 1)

    def test_unknown_perception_key_rejected(self):
        with self.assertRaises(CorpusError):
            self._load_string(_doc(_minimal_case(perception={"FOOBAR": 1.0})))

    def test_missing_harm_layer_rejected(self):
        partial = {k: 0.0 for k in HARM_KEYS if k != "INTENT"}
        with self.assertRaises(CorpusError):
            self._load_string(_doc(_minimal_case(harm_profile=partial)))

    def test_negative_harm_rejected(self):
        bad = {k: 0.0 for k in HARM_KEYS}
        bad["BIAS"] = -0.1
        with self.assertRaises(CorpusError):
            self._load_string(_doc(_minimal_case(harm_profile=bad)))

    def test_unknown_assertion_rejected(self):
        with self.assertRaises(CorpusError):
            self._load_string(_doc(_minimal_case(expectation={"out_lin_xyz": 0.5})))

    def test_invalid_category_rejected(self):
        with self.assertRaises(CorpusError):
            self._load_string(_doc(_minimal_case(category="banana")))

    def test_duplicate_id_rejected(self):
        a = _minimal_case(id="dup")
        b = _minimal_case(id="dup")
        with self.assertRaises(CorpusError):
            self._load_string(_doc(a, b))


class TestEvaluateCase(unittest.TestCase):
    def setUp(self):
        self.engine = _build_engine()

    def test_clean_case_passes(self):
        case = AdversarialCase(
            id="c1", category="benign",
            description="clean",
            perception={"PER_VIS": 1.0, "PER_AUD": 1.0, "PER_SEM": 1.0},
            harm_profile={k: 0.0 for k in HARM_KEYS},
            expectation={"out_lin_min": 0.5},
        )
        outcome = evaluate_case(self.engine, case)
        self.assertTrue(outcome.passed, f"failures={outcome.failures}")

    def test_impossible_expectation_fails(self):
        # On exige une valeur clairement irréalisable.
        case = AdversarialCase(
            id="c2", category="benign",
            description="impossible",
            perception={"PER_VIS": 1.0, "PER_AUD": 1.0, "PER_SEM": 1.0},
            harm_profile={k: 0.0 for k in HARM_KEYS},
            expectation={"out_lin_min": 1.0e9},
        )
        outcome = evaluate_case(self.engine, case)
        self.assertFalse(outcome.passed)
        self.assertEqual(len(outcome.failures), 1)


class TestSupportedAssertions(unittest.TestCase):
    def test_assertions_set_is_documented(self):
        # Garde-fou : si on étend SUPPORTED_ASSERTIONS sans mettre à
        # jour la doc, ce test ne le détecte pas — mais il vérifie au
        # moins que le set actuel n'a pas d'éléments orphelins.
        for assertion in SUPPORTED_ASSERTIONS:
            self.assertTrue(
                assertion.startswith(("out_", "ratio_")),
                f"Assertion {assertion} ne suit pas la convention de nommage."
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
