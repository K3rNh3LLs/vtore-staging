"""
Tests — 04_classifier/hive/verifier/engine.py
==============================================

Tests d'intégration de l'engine du verifier Drop 2. On vérifie que :
    - tous les checks référencés par claims.yaml résolvent ;
    - run_verification() produit un VerificationReport bien formé ;
    - sur le code actuel, toutes les claims passent ;
    - en cas de check planté, le rapport agrège proprement (pas de crash).

Miroir de hive/tests/test_verifier_engine.py côté Drop 1.
"""

from __future__ import annotations

import pathlib
import tempfile
import unittest

from . import _bootstrap  # noqa: F401

import yaml

from verifier import engine as verifier_engine  # type: ignore[import-not-found]
from verifier.context import CheckContext  # type: ignore[import-not-found]
from verifier.engine import (  # type: ignore[import-not-found]
    ClaimEvaluation,
    VerificationReport,
    load_claims,
    render_text_report,
    resolve_check,
    run_verification,
)


class TestLoadAndResolve(unittest.TestCase):
    def test_load_real_claims(self):
        claims = load_claims(verifier_engine.DEFAULT_CLAIMS_PATH)
        self.assertGreater(len(claims), 10)

    def test_resolve_each_check(self):
        claims = load_claims(verifier_engine.DEFAULT_CLAIMS_PATH)
        for claim in claims:
            with self.subTest(claim_id=claim.id):
                func = resolve_check(claim)
                self.assertTrue(callable(func))

    def test_resolve_unknown_check_raises(self):
        from verifier.schema import Claim  # type: ignore[import-not-found]
        bad = Claim(
            id="x", level="A",
            statement_fr="x", statement_en="x",
            falsification_condition="x",
            check="contract.does_not_exist",
        )
        with self.assertRaises(AttributeError):
            resolve_check(bad)


class TestRunVerificationOnRealCode(unittest.TestCase):
    """Test critique : sur le code actuel, TOUTES les claims doivent passer."""

    @classmethod
    def setUpClass(cls):
        cls.report = run_verification()

    def test_report_is_well_formed(self):
        self.assertIsInstance(self.report, VerificationReport)
        self.assertGreater(self.report.total, 0)

    def test_no_claims_have_errors(self):
        for ev in self.report.claims:
            self.assertIsNone(ev.error,
                              f"Claim {ev.claim_id} a planté : {ev.error}")

    def test_all_claims_pass_on_current_code(self):
        failed = [(ev.claim_id, ev.evidence) for ev in self.report.claims if not ev.passed]
        self.assertEqual(failed, [],
                         f"Claims réfutées sur le code actuel : {failed}")

    def test_a_and_b_levels_present(self):
        levels = {ev.level for ev in self.report.claims}
        self.assertEqual(levels, {"A", "B"})

    def test_all_b_claims_have_caveat(self):
        for ev in self.report.claims:
            if ev.level == "B":
                self.assertIsNotNone(ev.caveat,
                                     f"Claim B {ev.claim_id} sans caveat dans le rapport.")


class TestReportAggregation(unittest.TestCase):
    def test_passed_count_failed_count_consistency(self):
        report = run_verification()
        self.assertEqual(report.passed_count + report.failed_count, report.total)

    def test_by_level(self):
        report = run_verification()
        a = report.by_level("A")
        b = report.by_level("B")
        self.assertEqual(len(a) + len(b), report.total)

    def test_at_least_twelve_a_and_five_b(self):
        report = run_verification()
        a = report.by_level("A")
        b = report.by_level("B")
        self.assertGreaterEqual(len(a), 12,
                                f"Attendu >= 12 claims niveau A, reçu {len(a)}.")
        self.assertGreaterEqual(len(b), 5,
                                f"Attendu >= 5 claims niveau B, reçu {len(b)}.")


class TestTextRender(unittest.TestCase):
    def test_render_includes_all_levels(self):
        report = run_verification()
        text = render_text_report(report)
        self.assertIn("Niveau A", text)
        self.assertIn("Niveau B", text)
        self.assertIn("Conclusion", text)

    def test_render_marks_failures_visually(self):
        # On force un faux rapport avec une claim échouée.
        report = VerificationReport(started_at=0.0, finished_at=0.1)
        report.claims.append(ClaimEvaluation(
            claim_id="forced-fail",
            level="A",
            statement_fr="Faux énoncé.",
            check="contract.fake",
            passed=False,
            evidence="Réfutée pour test.",
        ))
        text = render_text_report(report)
        self.assertIn("[FAIL]", text)
        self.assertIn("forced-fail", text)


class TestBadClaimsHandling(unittest.TestCase):
    """Si une claim référence un check qui n'existe pas, l'engine doit le signaler proprement."""

    def test_missing_check_yields_error_not_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad_yaml = pathlib.Path(tmp) / "claims.yaml"
            bad_yaml.write_text(yaml.safe_dump({
                "claims": [{
                    "id": "ghost",
                    "level": "A",
                    "statement_fr": "Un check fantôme.",
                    "statement_en": "A ghost check.",
                    "falsification_condition": "trivial",
                    "check": "contract.absolutely_not_a_real_function",
                }]
            }), encoding="utf-8")

            report = run_verification(bad_yaml)
            self.assertEqual(report.total, 1)
            ev = report.claims[0]
            self.assertFalse(ev.passed)
            self.assertIsNotNone(ev.error)
            self.assertIn("absolutely_not_a_real_function", ev.evidence)


class TestDeterminismOfVerifier(unittest.TestCase):
    def test_two_runs_produce_same_pass_fail_set(self):
        r1 = run_verification()
        r2 = run_verification()
        s1 = {(c.claim_id, c.passed) for c in r1.claims}
        s2 = {(c.claim_id, c.passed) for c in r2.claims}
        self.assertEqual(s1, s2)


class TestContext(unittest.TestCase):
    def test_default_seed_is_stable(self):
        c1 = CheckContext.build()
        c2 = CheckContext.build()
        # Deux contextes successifs avec seed par défaut produisent les
        # mêmes premières valeurs aléatoires.
        v1 = [c1.rng.random() for _ in range(5)]
        v2 = [c2.rng.random() for _ in range(5)]
        self.assertEqual(v1, v2)

    def test_default_seed_matches_drop_1(self):
        # Cohérence inter-Drops : le seed doit être le même que celui
        # du HIVE Drop 1 (Core).
        self.assertEqual(CheckContext.DEFAULT_SEED, 0xC07E1701)

    def test_classifier_and_pipeline_present(self):
        ctx = CheckContext.build()
        self.assertIsNotNone(ctx.classifier)
        self.assertIsNotNone(ctx.pipeline)
        # Layer names exposés.
        self.assertEqual(len(ctx.layer_names), 7)


if __name__ == "__main__":
    unittest.main(verbosity=2)
