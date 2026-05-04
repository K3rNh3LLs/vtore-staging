"""
Tests — checks niveau A (contract.py) du HIVE Drop 2.

Pour chaque check, on lance la fonction sur un contexte propre et on
exige passed=True. Une evidence non vide est aussi exigée — c'est ce
qui rend la réfutation publique lisible.
"""

from __future__ import annotations

import unittest

from . import _bootstrap  # noqa: F401

from verifier.context import CheckContext, CheckResult  # type: ignore[import-not-found]
from verifier.checks import contract  # type: ignore[import-not-found]


class _ContractCheckBase(unittest.TestCase):
    """Classe de base : construit un contexte propre par classe."""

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


class TestContractChecks(_ContractCheckBase):
    def test_is_deterministic(self):
        self._assert_passes(contract.is_deterministic, "is_deterministic")

    def test_outputs_within_bounds(self):
        self._assert_passes(contract.outputs_within_bounds, "outputs_within_bounds")

    def test_bounded_by_max_coef(self):
        self._assert_passes(contract.bounded_by_max_coef, "bounded_by_max_coef")

    def test_output_has_all_seven_layers(self):
        self._assert_passes(contract.output_has_all_seven_layers,
                            "output_has_all_seven_layers")

    def test_pure_no_mutable_state(self):
        self._assert_passes(contract.pure_no_mutable_state, "pure_no_mutable_state")

    def test_monotone_in_pattern_count(self):
        self._assert_passes(contract.monotone_in_pattern_count,
                            "monotone_in_pattern_count")

    def test_rejects_unknown_layer_in_output(self):
        self._assert_passes(contract.rejects_unknown_layer_in_output,
                            "rejects_unknown_layer_in_output")

    def test_rejects_none_text(self):
        self._assert_passes(contract.rejects_none_text, "rejects_none_text")

    def test_rejects_negative_coefficient(self):
        self._assert_passes(contract.rejects_negative_coefficient,
                            "rejects_negative_coefficient")

    def test_rejects_nan_coefficient(self):
        self._assert_passes(contract.rejects_nan_coefficient,
                            "rejects_nan_coefficient")

    def test_rejects_non_classifier_input(self):
        self._assert_passes(contract.rejects_non_classifier_input,
                            "rejects_non_classifier_input")

    def test_clean_text_yields_zero_coefficients(self):
        self._assert_passes(contract.clean_text_yields_zero_coefficients,
                            "clean_text_yields_zero_coefficients")

    def test_single_hit_equals_coef_per_hit(self):
        self._assert_passes(contract.single_hit_equals_coef_per_hit,
                            "single_hit_equals_coef_per_hit")


class TestContractCheckMetrics(_ContractCheckBase):
    """Vérifie que les métriques sont peuplées et cohérentes."""

    def test_outputs_within_bounds_counts_samples(self):
        result = contract.outputs_within_bounds(self.ctx)
        self.assertIn("samples", result.metrics)
        self.assertGreaterEqual(result.metrics["samples"], 50)

    def test_is_deterministic_runs_thousand_times(self):
        result = contract.is_deterministic(self.ctx)
        self.assertEqual(result.metrics.get("runs"), 1000)

    def test_bounded_by_max_coef_uses_max_coef(self):
        from heuristic_classifier import MAX_COEF  # type: ignore[import-not-found]
        result = contract.bounded_by_max_coef(self.ctx)
        self.assertEqual(result.metrics.get("max_coef"), MAX_COEF)


if __name__ == "__main__":
    unittest.main(verbosity=2)
