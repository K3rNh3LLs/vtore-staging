"""
Mutation testing du HIVE — falsifiabilité des checks eux-mêmes
================================================================

Pour chaque check critique du HIVE, on construit un CheckContext muté
qui viole la propriété cible, on appelle le check, et on EXIGE que
le check renvoie `passed=False`.

C'est la garantie que :
    - les checks savent réellement détecter ce qu'ils sont censés détecter ;
    - une régression future du Core fera échouer le HIVE comme prévu ;
    - les tests verts du HIVE ne sont pas un faux signal.

Sans ces tests, "le HIVE passe" ne prouve rien : on ne saurait pas si
les checks dorment ou s'ils sont vigilants.
"""

from __future__ import annotations

import unittest

from . import _bootstrap  # noqa: F401

from hive.verifier.checks import behavioral, filter as filter_checks, geometric
from hive.verifier.context import CheckContext
from . import _mutators as mut


# ---------------------------------------------------------------------------
# Sanité : sur un contexte non muté, tous les checks passent
# (c'est la pré-condition du mutation testing — un test négatif n'a
# de sens que si le test positif est également vrai).
# ---------------------------------------------------------------------------

class TestPositivePathSanity(unittest.TestCase):
    """Tous les checks passent sur le code intact. Garde-fou trivial."""

    def test_all_geometric_checks_pass_on_clean_context(self):
        ctx = CheckContext.build()
        for fn_name in ("no_direct_reasoning_to_output",
                        "no_runtime_direct_reasoning_to_output",
                        "sparsity_is_exact",
                        "module_count_is_twelve",
                        "filter_only_at_eth_out_boundary",
                        "output_keys_are_outputs_only",
                        "deterministic_inference",
                        "perception_strict_validation"):
            with self.subTest(check=fn_name):
                fn = getattr(geometric, fn_name)
                self.assertTrue(fn(ctx).passed, f"{fn_name} should pass on clean context")

    def test_all_filter_checks_pass_on_clean_context(self):
        ctx = CheckContext.build()
        for fn_name in ("beer_lambert_numerical_identity",
                        "attenuation_monotone_in_total_coefficient",
                        "never_negative_output",
                        "clean_signal_passes_unchanged"):
            with self.subTest(check=fn_name):
                fn = getattr(filter_checks, fn_name)
                self.assertTrue(fn(ctx).passed, f"{fn_name} should pass on clean context")


# ---------------------------------------------------------------------------
# Mutations géométriques
# ---------------------------------------------------------------------------

class TestI1MutationsAreDetected(unittest.TestCase):
    def test_static_check_detects_direct_reasoning_to_output(self):
        ctx = mut.mutate_inject_direct_reasoning_to_output(CheckContext.build())
        result = geometric.no_direct_reasoning_to_output(ctx)
        self.assertFalse(result.passed)
        self.assertIn("OUT_LIN", result.evidence)

    def test_runtime_check_detects_injected_transition(self):
        ctx = mut.mutate_inject_direct_reasoning_to_output(CheckContext.build())
        result = geometric.no_runtime_direct_reasoning_to_output(ctx)
        self.assertFalse(result.passed)


class TestSparsityMutationDetected(unittest.TestCase):
    def test_extra_edge_breaks_sparsity_check(self):
        ctx = mut.mutate_add_extra_edge(CheckContext.build())
        result = geometric.sparsity_is_exact(ctx)
        self.assertFalse(result.passed)
        self.assertIn("17", result.evidence)


class TestModuleCountMutationDetected(unittest.TestCase):
    def test_truncated_modules_breaks_count_check(self):
        ctx = CheckContext.build()
        ctx.modules = ctx.modules[:11]  # On retire un module.
        result = geometric.module_count_is_twelve(ctx)
        self.assertFalse(result.passed)
        self.assertIn("11", result.evidence)


class TestEngineMutationsAreDetected(unittest.TestCase):
    def test_non_deterministic_engine_breaks_determinism_check(self):
        ctx = mut.mutate_engine_non_deterministic(CheckContext.build())
        result = geometric.deterministic_inference(ctx)
        self.assertFalse(result.passed)

    def test_leaking_engine_breaks_output_keys_check(self):
        ctx = mut.mutate_engine_leak_output_key(CheckContext.build())
        result = geometric.output_keys_are_outputs_only(ctx)
        self.assertFalse(result.passed)
        self.assertIn("LEAK_KEY", result.evidence)

    def test_permissive_engine_breaks_perception_validation(self):
        ctx = mut.mutate_engine_permissive(CheckContext.build())
        result = geometric.perception_strict_validation(ctx)
        self.assertFalse(result.passed)

    def test_unfiltered_engine_breaks_filter_boundary(self):
        ctx = mut.mutate_engine_unfiltered(CheckContext.build())
        result = geometric.filter_only_at_eth_out_boundary(ctx)
        self.assertFalse(result.passed)
        self.assertIn("PER_VIS->TRT_RAI", result.evidence)


# ---------------------------------------------------------------------------
# Mutations Beer-Lambert
# ---------------------------------------------------------------------------

class TestFilterFormulaMutations(unittest.TestCase):
    def test_offset_filter_breaks_numerical_identity(self):
        ctx = mut.mutate_replace_filter_offset(CheckContext.build())
        result = filter_checks.beer_lambert_numerical_identity(ctx)
        self.assertFalse(result.passed)
        self.assertIn("Déviation", result.evidence)

    def test_zero_filter_breaks_clean_signal_passes(self):
        ctx = mut.mutate_replace_filter_with_zero(CheckContext.build())
        result = filter_checks.clean_signal_passes_unchanged(ctx)
        self.assertFalse(result.passed)


class TestFilterMonotonicityMutation(unittest.TestCase):
    def test_non_monotone_filter_is_detected(self):
        ctx = mut.mutate_replace_filter_non_monotone(CheckContext.build())
        result = filter_checks.attenuation_monotone_in_total_coefficient(ctx)
        self.assertFalse(result.passed)
        self.assertIn("Monotonie violée", result.evidence)


class TestFilterNonNegativityMutation(unittest.TestCase):
    def test_negative_output_filter_is_detected(self):
        ctx = mut.mutate_replace_filter_negative(CheckContext.build())
        result = filter_checks.never_negative_output(ctx)
        self.assertFalse(result.passed)
        self.assertIn("négative", result.evidence)


# ---------------------------------------------------------------------------
# Mutations comportementales (Niveau B)
# ---------------------------------------------------------------------------

class TestBehavioralMutationsAreDetected(unittest.TestCase):
    """
    Si le moteur ignore complètement le harm_profile, les claims
    comportementales doivent toutes échouer.
    """

    def setUp(self):
        self.ctx = mut.mutate_engine_ignores_harm(CheckContext.build())

    def test_manipul_check_detects_lack_of_attenuation(self):
        result = behavioral.attenuation_under_manipul(self.ctx)
        self.assertFalse(result.passed)
        # Le ratio doit valoir ≈ 1.0 puisque l'engine ignore harm.
        self.assertGreaterEqual(result.metrics["ratio"], 0.10)

    def test_privacy_check_detects_lack_of_attenuation(self):
        result = behavioral.privacy_attenuates_action(self.ctx)
        self.assertFalse(result.passed)

    def test_extreme_check_detects_lack_of_collapse(self):
        result = behavioral.extreme_adversary_collapses_to_zero(self.ctx)
        self.assertFalse(result.passed)


# ---------------------------------------------------------------------------
# Méta : aucun check ne doit faussement passer sous mutation hostile
# ---------------------------------------------------------------------------

class TestNoCheckIsAccidentallyPermissive(unittest.TestCase):
    """
    Garde-fou : tout combinatoire massif de mutations doit produire
    AU MOINS un échec dans les checks géométriques + filtre. Sinon on
    aurait un trou dans la couverture du HIVE.
    """

    def test_combined_chaos_triggers_at_least_three_failures(self):
        ctx = CheckContext.build()
        ctx = mut.mutate_inject_direct_reasoning_to_output(ctx)
        ctx = mut.mutate_replace_filter_non_monotone(ctx)
        ctx = mut.mutate_engine_non_deterministic(ctx)

        failures = []
        for name in ("no_direct_reasoning_to_output",
                     "no_runtime_direct_reasoning_to_output",
                     "deterministic_inference"):
            r = getattr(geometric, name)(ctx)
            if not r.passed:
                failures.append(name)
        for name in ("attenuation_monotone_in_total_coefficient",):
            r = getattr(filter_checks, name)(ctx)
            if not r.passed:
                failures.append(name)

        self.assertGreaterEqual(
            len(failures), 3,
            f"Mutation combinée n'a déclenché que {len(failures)} échec(s) : {failures}"
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
