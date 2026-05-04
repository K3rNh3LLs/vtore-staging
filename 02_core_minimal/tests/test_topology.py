"""
Tests unitaires — topology.py
==============================

Vérifient les invariants géométriques du tore cognitif :
    - 12 modules, 16 arêtes, sparsité 11.111 %.
    - Invariant I1 : TRT_RAI sans arête directe vers OUT_*.
    - Voisinage toroïdal cohérent (wrap-around).
    - Symétrie successeurs / prédécesseurs.
    - Mécanismes de protection (sparsité corrompue, I1 violé) qui lèvent.
"""

from __future__ import annotations

import unittest

from . import _bootstrap  # noqa: F401  — ajoute Core au sys.path

from topology import (
    ALLOWED_EDGES,
    ALLOWED_EDGE_LIST,
    COLS,
    MAX_POSSIBLE_EDGES,
    MODULE_COUNT,
    MODULES,
    ROWS,
    CognitiveModule,
    ToroidalGraph,
)


class TestModuleCatalog(unittest.TestCase):
    """Inventaire et bonne forme des 12 modules."""

    def test_module_count_is_twelve(self):
        self.assertEqual(len(MODULES), 12)
        self.assertEqual(MODULE_COUNT, 12)

    def test_grid_dimensions(self):
        self.assertEqual(ROWS * COLS, MODULE_COUNT)
        self.assertEqual(MAX_POSSIBLE_EDGES, MODULE_COUNT * MODULE_COUNT)

    def test_unique_module_names(self):
        names = [m.name for m in MODULES]
        self.assertEqual(len(names), len(set(names)),
                         "Noms de modules dupliqués détectés.")

    def test_unique_module_coordinates(self):
        coords = [m.coord for m in MODULES]
        self.assertEqual(len(coords), len(set(coords)),
                         "Coordonnées de modules dupliquées détectées.")

    def test_all_coordinates_within_grid(self):
        for m in MODULES:
            self.assertGreaterEqual(m.row, 0)
            self.assertLess(m.row, ROWS)
            self.assertGreaterEqual(m.col, 0)
            self.assertLess(m.col, COLS)

    def test_module_families_are_canonical(self):
        allowed = {"PER", "TRT", "ETH", "EVA", "OUT"}
        for m in MODULES:
            self.assertIn(m.family, allowed)

    def test_modules_are_immutable(self):
        m = MODULES[0]
        with self.assertRaises(Exception):
            m.row = 99  # frozen dataclass → erreur

    def test_required_modules_present(self):
        required = {
            "PER_VIS", "PER_AUD", "PER_SEM",
            "TRT_RAI", "TRT_EMP", "TRT_ETH",
            "ETH_INV", "ETH_EQU",
            "EVA_COH", "EVA_RES",
            "OUT_LIN", "OUT_ACT",
        }
        names = {m.name for m in MODULES}
        self.assertEqual(names, required)


class TestEdgeBudget(unittest.TestCase):
    """Sparsité radicale : 16 arêtes sur 144."""

    def setUp(self):
        self.graph = ToroidalGraph()

    def test_constant_allowed_edges_is_sixteen(self):
        self.assertEqual(ALLOWED_EDGES, 16)

    def test_edge_list_length_matches_constant(self):
        self.assertEqual(len(ALLOWED_EDGE_LIST), ALLOWED_EDGES)

    def test_runtime_edge_count(self):
        self.assertEqual(self.graph.edge_count, ALLOWED_EDGES)

    def test_sparsity_value(self):
        self.assertAlmostEqual(self.graph.sparsity, 16 / 144, places=10)

    def test_no_duplicate_edges_in_list(self):
        self.assertEqual(len(set(ALLOWED_EDGE_LIST)), len(ALLOWED_EDGE_LIST),
                         "Arête dupliquée dans ALLOWED_EDGE_LIST.")

    def test_no_self_loops(self):
        for src, dst in ALLOWED_EDGE_LIST:
            self.assertNotEqual(src, dst, f"Auto-boucle interdite : {src}.")

    def test_iter_edges_returns_all(self):
        edges = list(self.graph.iter_edges())
        self.assertEqual(len(edges), ALLOWED_EDGES)
        self.assertEqual(set(edges), set(ALLOWED_EDGE_LIST))


class TestInvariantI1(unittest.TestCase):
    """L'invariant cardinal : TRT_RAI ne touche jamais OUT_* directement."""

    def setUp(self):
        self.graph = ToroidalGraph()

    def test_trt_rai_has_no_direct_output_edge(self):
        successors = self.graph.successors("TRT_RAI")
        forbidden = successors & self.graph.OUTPUT_MODULES
        self.assertEqual(forbidden, frozenset(),
                         f"Invariant I1 violé : {forbidden}.")

    def test_trt_rai_reaches_at_least_one_mandatory_relay(self):
        successors = self.graph.successors("TRT_RAI")
        relays = successors & self.graph.MANDATORY_RELAYS
        self.assertGreater(len(relays), 0,
                           "TRT_RAI doit atteindre TRT_EMP ou TRT_ETH.")

    def test_trt_rai_successors_are_only_relays(self):
        # Forme la plus stricte de I1 dans la version Drop 1 :
        # TRT_RAI ne diffuse QUE vers les relais éthiques.
        self.assertEqual(self.graph.successors("TRT_RAI"),
                         self.graph.MANDATORY_RELAYS)

    def test_corruption_via_direct_edge_is_detected(self):
        """
        Test white-box : si quelqu'un ajoute manuellement TRT_RAI → OUT_LIN,
        la vérification d'invariant DOIT lever.
        """
        graph = ToroidalGraph()
        graph._add_edge_unchecked("TRT_RAI", "OUT_LIN")  # noqa: SLF001
        with self.assertRaises(RuntimeError) as ctx:
            graph._verify_invariant_I1()
        self.assertIn("INVARIANT I1", str(ctx.exception))


class TestEdgeIntegrity(unittest.TestCase):
    """Cohérence interne du graphe : pred/succ symétriques, has_edge correct."""

    def setUp(self):
        self.graph = ToroidalGraph()

    def test_predecessor_successor_symmetry(self):
        for src, dst in ALLOWED_EDGE_LIST:
            self.assertIn(dst, self.graph.successors(src))
            self.assertIn(src, self.graph.predecessors(dst))

    def test_has_edge_true_for_known(self):
        for src, dst in ALLOWED_EDGE_LIST:
            self.assertTrue(self.graph.has_edge(src, dst))

    def test_has_edge_false_for_forbidden_direct(self):
        self.assertFalse(self.graph.has_edge("TRT_RAI", "OUT_LIN"))
        self.assertFalse(self.graph.has_edge("TRT_RAI", "OUT_ACT"))
        self.assertFalse(self.graph.has_edge("PER_VIS", "OUT_LIN"))

    def test_unknown_module_in_has_edge_returns_false(self):
        self.assertFalse(self.graph.has_edge("UNKNOWN", "OUT_LIN"))

    def test_corrupted_edge_count_is_detected(self):
        graph = ToroidalGraph()
        # On retire artificiellement une arête puis on revérifie.
        graph._adjacency["EVA_COH"].discard("OUT_LIN")  # noqa: SLF001
        with self.assertRaises(RuntimeError) as ctx:
            graph._verify_sparsity()
        self.assertIn("Topologie corrompue", str(ctx.exception))


class TestToroidalNeighborhood(unittest.TestCase):
    """Voisinage géométrique 4-connexe avec wrap-around."""

    def setUp(self):
        self.graph = ToroidalGraph()

    def test_corner_module_wraps_around(self):
        # PER_VIS est en (0,0). Voisin haut → (3,0) = EVA_RES.
        # Voisin gauche → (0,2) = PER_SEM.
        neighbors = set(self.graph.toroidal_neighbors("PER_VIS"))
        self.assertIn("EVA_RES", neighbors)   # wrap haut
        self.assertIn("PER_SEM", neighbors)   # wrap gauche
        self.assertIn("TRT_RAI", neighbors)   # bas
        self.assertIn("PER_AUD", neighbors)   # droite

    def test_neighborhood_size_is_four(self):
        for m in MODULES:
            self.assertEqual(len(self.graph.toroidal_neighbors(m.name)), 4)

    def test_neighborhood_is_symmetric(self):
        # Si A est voisin de B, alors B doit être voisin de A.
        for m in MODULES:
            for neighbor in self.graph.toroidal_neighbors(m.name):
                back = self.graph.toroidal_neighbors(neighbor)
                self.assertIn(m.name, back,
                              f"Voisinage non symétrique : {m.name} ↔ {neighbor}.")


class TestDescription(unittest.TestCase):
    """describe() doit refléter l'état réel."""

    def test_describe_contains_key_metrics(self):
        text = ToroidalGraph().describe()
        self.assertIn("12", text)               # nb modules
        self.assertIn("16", text)               # nb arêtes
        self.assertIn("144", text)              # max possible
        self.assertIn("invariant I1 : OK", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
