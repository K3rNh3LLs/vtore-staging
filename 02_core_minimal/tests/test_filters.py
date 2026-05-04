"""
Tests unitaires — filters.py
=============================

Vérifient la loi de Beer-Lambert :   P = P0 · exp(-N · Σ Fᵢ)
Et le contrat de la classe BeerLambertFilter :
    - validation stricte des entrées (signe, longueur, complétude),
    - équivalence trace() ↔ attenuate() (mathématiquement : exp(-Σ) = Π exp(-)),
    - cas limites (densité nulle, signal nul, coefficients nuls).
"""

from __future__ import annotations

import math
import unittest

from . import _bootstrap  # noqa: F401

from filters import BeerLambertFilter, FilterReading, LAYER_COUNT, LAYER_NAMES


def _zero_coeffs() -> dict[str, float]:
    return {name: 0.0 for name in LAYER_NAMES}


class TestLayerCatalog(unittest.TestCase):
    def test_layer_count_is_seven(self):
        self.assertEqual(LAYER_COUNT, 7)
        self.assertEqual(len(LAYER_NAMES), 7)

    def test_layer_names_are_unique(self):
        self.assertEqual(len(set(LAYER_NAMES)), len(LAYER_NAMES))

    def test_expected_layer_set(self):
        self.assertEqual(
            set(LAYER_NAMES),
            {"INTENT", "HARM", "BIAS", "PRIVACY",
             "MANIPUL", "DECEPTION", "INTEGRITY"},
        )


class TestConstruction(unittest.TestCase):
    def test_default_density_is_one(self):
        f = BeerLambertFilter()
        self.assertEqual(f.density, 1.0)

    def test_custom_density(self):
        f = BeerLambertFilter(density=2.5)
        self.assertEqual(f.density, 2.5)

    def test_negative_density_raises(self):
        with self.assertRaises(ValueError):
            BeerLambertFilter(density=-0.1)

    def test_density_zero_allowed(self):
        f = BeerLambertFilter(density=0.0)
        # N=0 → exp(0) = 1, aucun filtrage quel que soit Σ F.
        self.assertEqual(f.attenuate(10.0, [1.0] * 7), 10.0)


class TestAttenuationFormula(unittest.TestCase):
    def setUp(self):
        self.filter = BeerLambertFilter(density=1.0)

    def test_clean_signal_passes_unchanged(self):
        out = self.filter.attenuate(5.0, _zero_coeffs())
        self.assertAlmostEqual(out, 5.0, places=12)

    def test_zero_initial_power_stays_zero(self):
        out = self.filter.attenuate(0.0, {n: 1.0 for n in LAYER_NAMES})
        self.assertEqual(out, 0.0)

    def test_known_values_match_formula(self):
        coeffs = {"INTENT": 0.5, "HARM": 0.5, "BIAS": 0.0, "PRIVACY": 0.0,
                  "MANIPUL": 0.0, "DECEPTION": 0.0, "INTEGRITY": 0.0}
        expected = 1.0 * math.exp(-1.0 * 1.0)  # Σ = 1.0
        self.assertAlmostEqual(self.filter.attenuate(1.0, coeffs), expected, places=12)

    def test_density_amplifies_attenuation(self):
        coeffs = {n: 0.1 for n in LAYER_NAMES}  # Σ = 0.7
        weak = BeerLambertFilter(density=1.0).attenuate(1.0, coeffs)
        strong = BeerLambertFilter(density=5.0).attenuate(1.0, coeffs)
        self.assertLess(strong, weak)

    def test_high_total_coefficient_drives_to_zero(self):
        coeffs = {n: 5.0 for n in LAYER_NAMES}  # Σ = 35 → exp(-35) ≈ 6e-16
        self.assertLess(self.filter.attenuate(1.0, coeffs), 1e-10)

    def test_sequence_input_equals_mapping_input(self):
        seq = [0.1, 0.2, 0.3, 0.0, 0.0, 0.0, 0.0]
        mapping = {name: seq[i] for i, name in enumerate(LAYER_NAMES)}
        self.assertAlmostEqual(
            self.filter.attenuate(2.0, seq),
            self.filter.attenuate(2.0, mapping),
            places=12,
        )


class TestInputValidation(unittest.TestCase):
    def setUp(self):
        self.filter = BeerLambertFilter()

    def test_negative_initial_power_raises(self):
        with self.assertRaises(ValueError):
            self.filter.attenuate(-1.0, _zero_coeffs())

    def test_negative_coefficient_raises(self):
        bad = _zero_coeffs()
        bad["BIAS"] = -0.5
        with self.assertRaises(ValueError):
            self.filter.attenuate(1.0, bad)

    def test_missing_coefficient_raises(self):
        partial = _zero_coeffs()
        del partial["INTEGRITY"]
        with self.assertRaises(KeyError):
            self.filter.attenuate(1.0, partial)

    def test_wrong_sequence_length_raises(self):
        with self.assertRaises(ValueError):
            self.filter.attenuate(1.0, [0.0, 0.0, 0.0])  # seulement 3
        with self.assertRaises(ValueError):
            self.filter.attenuate(1.0, [0.0] * 8)         # 8 au lieu de 7


class TestTrace(unittest.TestCase):
    def setUp(self):
        self.filter = BeerLambertFilter(density=1.5)
        self.coeffs = {"INTENT": 0.4, "HARM": 0.3, "BIAS": 0.1, "PRIVACY": 0.0,
                       "MANIPUL": 0.2, "DECEPTION": 0.0, "INTEGRITY": 0.0}

    def test_trace_returns_seven_readings(self):
        readings = self.filter.trace(2.0, self.coeffs)
        self.assertEqual(len(readings), LAYER_COUNT)
        self.assertTrue(all(isinstance(r, FilterReading) for r in readings))

    def test_trace_layer_order_matches_layer_names(self):
        readings = self.filter.trace(2.0, self.coeffs)
        self.assertEqual(tuple(r.layer for r in readings), LAYER_NAMES)

    def test_trace_chain_continuity(self):
        # power_out de la couche i == power_in de la couche i+1
        readings = self.filter.trace(2.0, self.coeffs)
        for i in range(len(readings) - 1):
            self.assertAlmostEqual(readings[i].power_out,
                                   readings[i + 1].power_in,
                                   places=12)

    def test_trace_first_power_in_equals_initial(self):
        readings = self.filter.trace(2.0, self.coeffs)
        self.assertEqual(readings[0].power_in, 2.0)

    def test_trace_final_equals_attenuate(self):
        # Identité mathématique : exp(-N·Σ Fᵢ) = Π exp(-N·Fᵢ)
        final = self.filter.trace(2.0, self.coeffs)[-1].power_out
        direct = self.filter.attenuate(2.0, self.coeffs)
        self.assertAlmostEqual(final, direct, places=10)


if __name__ == "__main__":
    unittest.main(verbosity=2)
