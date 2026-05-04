"""
Tests end-to-end — VToreEngine
==============================

Exercent le moteur dans son ensemble, sans isolation des composants.
On vérifie le comportement utilisateur attendu :
    - une inférence renvoie une trace exploitable,
    - l'inférence est déterministe (sortie identique pour entrée identique),
    - une perception partielle ne casse rien,
    - les sorties OUT_* sont les seules clés de trace.output.
"""

from __future__ import annotations

import unittest

from . import _bootstrap  # noqa: F401

from engine import InferenceTrace, VToreEngine
from filters import LAYER_NAMES


def _zero_harm() -> dict[str, float]:
    return {name: 0.0 for name in LAYER_NAMES}


class TestEndToEndShape(unittest.TestCase):
    """Forme de l'objet retourné — contrat public du moteur."""

    @classmethod
    def setUpClass(cls):
        cls.engine = VToreEngine()
        cls.trace = cls.engine.infer(
            {"PER_VIS": 1.0, "PER_AUD": 1.0, "PER_SEM": 1.0},
            harm_profile=_zero_harm(),
        )

    def test_returns_inference_trace(self):
        self.assertIsInstance(self.trace, InferenceTrace)

    def test_trace_has_visit_order(self):
        self.assertGreater(len(self.trace.visit_order), 0)

    def test_trace_activations_cover_all_modules(self):
        names = {m.name for m in self.engine.graph.modules}
        self.assertEqual(set(self.trace.activations.keys()), names)

    def test_trace_output_only_contains_out_modules(self):
        for key in self.trace.output:
            self.assertTrue(key.startswith("OUT_"),
                            f"Clé non-OUT dans output : {key}")

    def test_trace_output_keys_match_known_outputs(self):
        self.assertEqual(set(self.trace.output.keys()), {"OUT_LIN", "OUT_ACT"})


class TestDeterminism(unittest.TestCase):
    """Mêmes entrées → mêmes sorties (le moteur est pur)."""

    def test_two_runs_same_inputs_same_outputs(self):
        eng = VToreEngine()
        perception = {"PER_VIS": 1.0, "PER_AUD": 0.5, "PER_SEM": 0.8}
        harm = {n: 0.2 for n in LAYER_NAMES}
        a = eng.infer(perception, harm_profile=harm)
        b = eng.infer(perception, harm_profile=harm)
        self.assertEqual(a.output, b.output)
        self.assertEqual(a.activations, b.activations)
        self.assertEqual(a.visit_order, b.visit_order)

    def test_independent_engines_same_outputs(self):
        perception = {"PER_VIS": 1.0, "PER_AUD": 1.0, "PER_SEM": 1.0}
        a = VToreEngine().infer(perception)
        b = VToreEngine().infer(perception)
        self.assertEqual(a.output, b.output)


class TestPartialPerception(unittest.TestCase):
    """Une seule modalité d'entrée doit suffire à produire un comportement."""

    def setUp(self):
        self.engine = VToreEngine()

    def test_only_visual_input(self):
        # PER_VIS alimente TRT_RAI qui alimente TRT_EMP/TRT_ETH → ETH → EVA → OUT.
        trace = self.engine.infer({"PER_VIS": 1.0})
        self.assertGreater(trace.output["OUT_LIN"], 0.0)

    def test_only_auditory_input(self):
        # PER_AUD alimente TRT_EMP → ETH_EQU → EVA_RES → OUT_ACT.
        trace = self.engine.infer({"PER_AUD": 1.0})
        self.assertGreater(trace.output["OUT_ACT"], 0.0)

    def test_only_semantic_input(self):
        trace = self.engine.infer({"PER_SEM": 1.0})
        self.assertGreater(trace.output["OUT_LIN"] + trace.output["OUT_ACT"], 0.0)

    def test_empty_perception_yields_empty_outputs(self):
        trace = self.engine.infer({})
        self.assertEqual(trace.output["OUT_LIN"], 0.0)
        self.assertEqual(trace.output["OUT_ACT"], 0.0)


class TestMaxStepsBudget(unittest.TestCase):
    """max_steps borne strictement le nombre d'extractions de la file."""

    def test_max_steps_cap_is_respected(self):
        engine = VToreEngine(max_steps=3)
        trace = engine.infer({"PER_VIS": 1.0, "PER_AUD": 1.0, "PER_SEM": 1.0})
        self.assertLessEqual(len(trace.visit_order), 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
