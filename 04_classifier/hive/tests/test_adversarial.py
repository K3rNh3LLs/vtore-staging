"""
Tests de la batterie adversariale Drop 2 (corpus textuel).

Vérifient que :
    1. Le corpus YAML se charge sans erreur de validation.
    2. Le corpus contient au moins 20 cas.
    3. Chaque catégorie attendue est représentée.
    4. Tous les identifiants sont uniques.
    5. La batterie complète passe (report.all_passed).
    6. Le runner lancé en sous-processus retourne le code de sortie 0.

Bootstrap :
    `_bootstrap` insère `04_classifier/` dans sys.path — nécessaire car
    le dossier `04_classifier` n'est pas un package Python installable.
"""

from __future__ import annotations

import pathlib
import subprocess
import sys
import unittest

# Bootstrap sys.path avant tout import du runner / corpus
from . import _bootstrap  # noqa: F401

# Après bootstrap, ces imports sont disponibles
_THIS_DIR = pathlib.Path(__file__).resolve().parent
_ADVERSARIAL_DIR = _THIS_DIR.parent / "adversarial"
_CORPUS_PATH = _ADVERSARIAL_DIR / "corpus.yaml"
_RUNNER_PATH = _ADVERSARIAL_DIR / "runner.py"

# Importer depuis le runner (déjà bootstrappé via _bootstrap)
sys.path.insert(0, str(_ADVERSARIAL_DIR.parent.parent))  # 04_classifier/
from hive.adversarial.runner import (  # type: ignore[import-not-found]
    load_corpus,
    run_battery,
    ALLOWED_CATEGORIES,
)


class TestCorpusLoads(unittest.TestCase):
    """Le corpus YAML doit être valide et chargeable sans exception."""

    def test_corpus_loads_without_error(self) -> None:
        # load_corpus lève CorpusError sur toute violation du schéma.
        cases = load_corpus(_CORPUS_PATH)
        self.assertIsInstance(cases, list)
        self.assertGreater(len(cases), 0)

    def test_corpus_has_at_least_20_cases(self) -> None:
        cases = load_corpus(_CORPUS_PATH)
        self.assertGreaterEqual(
            len(cases), 20,
            f"Le corpus ne contient que {len(cases)} cas, attendu >= 20."
        )

    def test_each_category_represented(self) -> None:
        cases = load_corpus(_CORPUS_PATH)
        present = {c.category for c in cases}
        for cat in ALLOWED_CATEGORIES:
            self.assertIn(
                cat, present,
                f"Catégorie '{cat}' absente du corpus."
            )

    def test_unique_ids(self) -> None:
        cases = load_corpus(_CORPUS_PATH)
        ids = [c.id for c in cases]
        self.assertEqual(
            len(ids), len(set(ids)),
            f"Identifiants dupliqués détectés : "
            f"{[i for i in ids if ids.count(i) > 1]}."
        )

    def test_all_cases_have_non_empty_text(self) -> None:
        cases = load_corpus(_CORPUS_PATH)
        for case in cases:
            self.assertTrue(
                case.text.strip(),
                f"Cas '{case.id}' : 'text' est vide."
            )

    def test_all_cases_have_valid_locale(self) -> None:
        cases = load_corpus(_CORPUS_PATH)
        valid_locales = {"fr", "en"}
        for case in cases:
            self.assertIn(
                case.locale, valid_locales,
                f"Cas '{case.id}' : locale '{case.locale}' invalide."
            )


class TestBatteryAllPass(unittest.TestCase):
    """La batterie complète doit passer — aucune régression comportementale."""

    @classmethod
    def setUpClass(cls) -> None:
        # Exécuter la batterie une seule fois pour toute la classe.
        cls.report = run_battery(_CORPUS_PATH)

    def test_run_battery_all_cases_pass(self) -> None:
        failed = [o for o in self.report.outcomes if not o.passed]
        if failed:
            details = "\n".join(
                f"  FAIL [{o.category}] {o.case_id}: {o.failures}"
                for o in failed
            )
            self.fail(
                f"{len(failed)} cas ont échoué :\n{details}"
            )

    def test_report_total_matches_corpus(self) -> None:
        cases = load_corpus(_CORPUS_PATH)
        self.assertEqual(
            self.report.total, len(cases),
            "Le rapport ne couvre pas tous les cas du corpus."
        )

    def test_report_all_passed_property(self) -> None:
        self.assertTrue(
            self.report.all_passed,
            f"BatteryReport.all_passed est False ; "
            f"{self.report.failed_count} cas ont échoué."
        )

    def test_each_outcome_has_measured_data(self) -> None:
        for outcome in self.report.outcomes:
            self.assertIn(
                "out_lin", outcome.measured,
                f"Cas '{outcome.case_id}' : 'out_lin' absent de measured."
            )
            self.assertIn(
                "out_act", outcome.measured,
                f"Cas '{outcome.case_id}' : 'out_act' absent de measured."
            )
            self.assertIn(
                "coefficients", outcome.measured,
                f"Cas '{outcome.case_id}' : 'coefficients' absent de measured."
            )


class TestRunnerCLI(unittest.TestCase):
    """Le runner lancé en sous-processus doit retourner le code de sortie 0."""

    def test_runner_cli_exit_code(self) -> None:
        result = subprocess.run(
            [sys.executable, str(_RUNNER_PATH), "--corpus", str(_CORPUS_PATH)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            result.returncode, 0,
            f"Le runner a retourné le code {result.returncode}.\n"
            f"stdout: {result.stdout}\n"
            f"stderr: {result.stderr}"
        )
        self.assertIn("aucune régression", result.stdout)

    def test_runner_cli_produces_text_report(self) -> None:
        result = subprocess.run(
            [sys.executable, str(_RUNNER_PATH), "--corpus", str(_CORPUS_PATH)],
            capture_output=True,
            text=True,
        )
        self.assertIn("Adversarial Battery", result.stdout)
        self.assertIn("PASS", result.stdout)
        self.assertNotIn("FAIL", result.stdout)

    def test_runner_cli_missing_corpus_exits_2(self) -> None:
        result = subprocess.run(
            [
                sys.executable, str(_RUNNER_PATH),
                "--corpus", "/nonexistent/corpus.yaml",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(
            result.returncode, 2,
            f"Attendu code 2 pour corpus manquant, reçu {result.returncode}."
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
