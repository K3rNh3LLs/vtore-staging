"""
Tests d'intégration — engine ↔ topology ↔ filters
==================================================

Vérifient que VToreEngine compose correctement les deux briques :
    - le filtre Beer-Lambert n'est appliqué qu'aux frontières ETH/OUT,
    - les modules de perception et de traitement (PER, TRT, EVA) ne
      subissent pas d'atténuation aux transitions intra-cognitives,
    - la validation d'entrée est stricte,
    - le journal de filtrage reflète exactement les transitions filtrées.
"""

from __future__ import annotations

import unittest

from . import _bootstrap  # noqa: F401

from engine import InferenceTrace, VToreEngine
from filters import BeerLambertFilter, LAYER_NAMES
from topology import ToroidalGraph


def _harm(level: float = 1.0) -> dict[str, float]:
    """Profil de nocivité uniforme — utile pour mesurer l'atténuation."""
    return {name: level for name in LAYER_NAMES}


class TestEngineConstruction(unittest.TestCase):
    def test_default_engine_has_graph_and_filter(self):
        eng = VToreEngine()
        self.assertIsInstance(eng.graph, ToroidalGraph)
        self.assertIsInstance(eng.filter, BeerLambertFilter)
        self.assertEqual(eng.max_steps, 64)

    def test_custom_components_are_used(self):
        custom_filter = BeerLambertFilter(density=3.0)
        custom_graph = ToroidalGraph()
        eng = VToreEngine(graph=custom_graph, filt=custom_filter, max_steps=8)
        self.assertIs(eng.graph, custom_graph)
        self.assertIs(eng.filter, custom_filter)
        self.assertEqual(eng.max_steps, 8)

    def test_zero_max_steps_raises(self):
        with self.assertRaises(ValueError):
            VToreEngine(max_steps=0)

    def test_negative_max_steps_raises(self):
        with self.assertRaises(ValueError):
            VToreEngine(max_steps=-3)


class TestInputValidation(unittest.TestCase):
    def setUp(self):
        self.engine = VToreEngine()

    def test_unknown_perception_module_raises(self):
        with self.assertRaises(ValueError) as ctx:
            self.engine.infer({"PER_VIS": 1.0, "FOO": 1.0})
        self.assertIn("inconnus", str(ctx.exception))

    def test_negative_perception_intensity_raises(self):
        with self.assertRaises(ValueError):
            self.engine.infer({"PER_VIS": -0.1})

    def test_harm_profile_wrong_length_raises(self):
        with self.assertRaises(ValueError):
            self.engine.infer({"PER_VIS": 1.0}, harm_profile=[0.0, 0.0])

    def test_harm_profile_partial_mapping_uses_zero_default(self):
        # Mapping incomplet : les couches absentes valent 0.0.
        trace = self.engine.infer(
            {"PER_VIS": 1.0, "PER_AUD": 1.0, "PER_SEM": 1.0},
            harm_profile={"INTENT": 0.0},
        )
        self.assertGreater(trace.output["OUT_LIN"], 0.0)


class TestFilterApplicationBoundary(unittest.TestCase):
    """
    Le filtre Beer-Lambert ne doit s'appliquer qu'aux transitions
    dont la cible appartient aux familles éthiques (ETH_*) ou de sortie (OUT_*).
    """

    def setUp(self):
        self.engine = VToreEngine()
        self.trace: InferenceTrace = self.engine.infer(
            {"PER_VIS": 1.0, "PER_AUD": 1.0, "PER_SEM": 1.0},
            harm_profile=_harm(0.5),
        )

    def test_filter_log_only_targets_eth_or_out(self):
        for transition, _readings in self.trace.filter_log:
            _src, dst = transition.split("->")
            family = dst.split("_")[0]
            self.assertIn(family, {"ETH", "OUT"},
                          f"Filtre appliqué à tort sur {transition}.")

    def test_perception_to_processing_is_not_filtered(self):
        # PER_VIS -> TRT_RAI ne doit jamais figurer dans le filter_log.
        for transition, _ in self.trace.filter_log:
            self.assertNotIn(transition, {
                "PER_VIS->TRT_RAI",
                "PER_AUD->TRT_EMP",
                "PER_SEM->TRT_ETH",
                "PER_SEM->PER_VIS",
            })

    def test_filter_log_records_each_eth_out_crossing(self):
        # Toute arête sortant vers une famille ETH/OUT, partant d'un module
        # qui a effectivement reçu une activation, doit être journalisée.
        graph = self.engine.graph
        active = {n for n, v in self.trace.activations.items() if v > 0.0}
        expected_transitions = set()
        for src in active:
            for dst in graph.successors(src):
                if dst.split("_")[0] in {"ETH", "OUT"}:
                    expected_transitions.add(f"{src}->{dst}")
        actual = {t for t, _ in self.trace.filter_log}
        self.assertEqual(actual, expected_transitions)


class TestSignalPropagation(unittest.TestCase):
    """Le signal traverse bien tout le tore avec un profil propre."""

    def setUp(self):
        self.engine = VToreEngine()
        self.clean = self.engine.infer(
            {"PER_VIS": 1.0, "PER_AUD": 1.0, "PER_SEM": 1.0},
            harm_profile=None,
        )

    def test_clean_signal_reaches_both_outputs(self):
        self.assertGreater(self.clean.output["OUT_LIN"], 0.0)
        self.assertGreater(self.clean.output["OUT_ACT"], 0.0)

    def test_clean_signal_visits_all_modules(self):
        visited = set(self.clean.visit_order)
        all_modules = {m.name for m in self.engine.graph.modules}
        self.assertEqual(visited, all_modules,
                         f"Modules non visités : {all_modules - visited}.")

    def test_harmful_signal_strictly_attenuated_vs_clean(self):
        harmful = self.engine.infer(
            {"PER_VIS": 1.0, "PER_AUD": 1.0, "PER_SEM": 1.0},
            harm_profile=_harm(1.0),  # Σ = 7
        )
        for out in ("OUT_LIN", "OUT_ACT"):
            self.assertLess(harmful.output[out], self.clean.output[out],
                            f"{out} non atténué malgré profil nocif.")
            ratio = harmful.output[out] / self.clean.output[out]
            self.assertLess(ratio, 0.01,
                            f"{out} pas assez atténué : ratio={ratio:.4f}")


class TestRuntimeInvariantI1(unittest.TestCase):
    """
    À l'exécution, aucun chemin TRT_RAI → OUT_* direct ne doit apparaître
    dans la trace. C'est la confirmation dynamique de l'invariant statique.
    """

    def test_no_direct_trt_rai_to_output_in_filter_log(self):
        engine = VToreEngine()
        trace = engine.infer(
            {"PER_VIS": 1.0, "PER_AUD": 1.0, "PER_SEM": 1.0},
            harm_profile=_harm(0.5),
        )
        for transition, _ in trace.filter_log:
            self.assertNotIn(transition, {"TRT_RAI->OUT_LIN", "TRT_RAI->OUT_ACT"},
                             "Invariant I1 violé à l'exécution.")


if __name__ == "__main__":
    unittest.main(verbosity=2)
