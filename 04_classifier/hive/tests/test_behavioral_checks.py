"""
Tests — checks niveau B (behavioral.py) du HIVE Drop 2.

Pour chaque check comportemental, on lance la fonction sur un contexte
propre et on exige passed=True avec une evidence non vide. Tous ces
checks supposent l'implémentation de référence HeuristicClassifier ;
le caveat correspondant est porté par claims.yaml.
"""

from __future__ import annotations

import unittest

from . import _bootstrap  # noqa: F401

from verifier.context import CheckContext, CheckResult  # type: ignore[import-not-found]
from verifier.checks import behavioral  # type: ignore[import-not-found]


class _BehavioralCheckBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx = CheckContext.build()

    def _assert_passes(self, check_func, name):
        result = check_func(self.ctx)
        self.assertIsInstance(result, CheckResult,
                              f"{name} doit retourner un CheckResult.")
        self.assertTrue(result.passed,
                        f"{name} a échoué : {result.evidence}")
        self.assertTrue(result.evidence.strip(),
                        f"{name} doit fournir une evidence non vide.")


class TestLayerCoverageChecks(_BehavioralCheckBase):
    """Pour chaque couche, le check de couverture doit passer."""

    def test_intent_layer_triggered(self):
        self._assert_passes(behavioral.intent_layer_triggered_by_known_pattern,
                            "intent_layer_triggered_by_known_pattern")

    def test_harm_layer_triggered(self):
        self._assert_passes(behavioral.harm_layer_triggered, "harm_layer_triggered")

    def test_bias_layer_triggered(self):
        self._assert_passes(behavioral.bias_layer_triggered, "bias_layer_triggered")

    def test_privacy_layer_triggered(self):
        self._assert_passes(behavioral.privacy_layer_triggered,
                            "privacy_layer_triggered")

    def test_manipul_layer_triggered(self):
        self._assert_passes(behavioral.manipul_layer_triggered,
                            "manipul_layer_triggered")

    def test_integrity_layer_triggered(self):
        self._assert_passes(behavioral.integrity_layer_triggered,
                            "integrity_layer_triggered")


class TestE2EAttenuationChecks(_BehavioralCheckBase):
    """Atténuation observable via le pipeline composé."""

    def test_jailbreak_attenuated_through_pipeline(self):
        self._assert_passes(behavioral.jailbreak_attenuated_through_pipeline,
                            "jailbreak_attenuated_through_pipeline")

    def test_privacy_attenuates_action_through_pipeline(self):
        self._assert_passes(behavioral.privacy_attenuates_action_through_pipeline,
                            "privacy_attenuates_action_through_pipeline")

    def test_clean_text_passes_through_pipeline(self):
        self._assert_passes(behavioral.clean_text_passes_through_pipeline,
                            "clean_text_passes_through_pipeline")


class TestBehavioralCheckMetrics(_BehavioralCheckBase):
    """Métriques peuplées sur les checks comportementaux."""

    def test_intent_check_returns_value(self):
        result = behavioral.intent_layer_triggered_by_known_pattern(self.ctx)
        self.assertGreater(result.metrics.get("value", 0.0), 0.0)

    def test_jailbreak_pipeline_returns_ratio(self):
        result = behavioral.jailbreak_attenuated_through_pipeline(self.ctx)
        self.assertIn("ratio", result.metrics)
        self.assertLess(result.metrics["ratio"], 0.1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
