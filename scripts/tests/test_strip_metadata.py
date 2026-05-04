"""
Tests — scripts/strip_metadata.py
==================================

Vérifient que :
    - le mode dry-run ne modifie aucun fichier ;
    - le mode --apply nettoie effectivement les fuites ;
    - les binaires sont listés mais jamais ouverts en écriture ;
    - après --apply, audit_metadata sur le même dépôt redevient propre.
"""

from __future__ import annotations

import pathlib
import tempfile
import unittest

from . import _bootstrap  # noqa: F401

import audit_metadata
import strip_metadata
from . import _fixtures


class TestDryRun(unittest.TestCase):
    def test_dry_run_does_not_modify_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fixtures.make_clean_repo(pathlib.Path(tmp))
            _fixtures.pollute_with_personal_metadata(root)

            target = root / "01_manifesto" / "README.md"
            before = target.read_text(encoding="utf-8")

            report = strip_metadata.run(root, apply=False)
            after = target.read_text(encoding="utf-8")

            self.assertEqual(before, after, "Dry-run a modifié un fichier !")
            self.assertIn(target, report.text_files_modified,
                          "Dry-run n'a pas signalé le fichier à nettoyer.")


class TestApplyMode(unittest.TestCase):
    """
    Vérifie que --apply substitue effectivement les patterns. Les valeurs
    d'origine (e-mails, chemins, handles) ne sont JAMAIS écrites en dur
    dans ce fichier de tests : elles sont reconstruites depuis les fixtures
    pour éviter de polluer le source avec des patterns scannables.
    """

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = _fixtures.make_clean_repo(pathlib.Path(self.tmp.name))
        _fixtures.pollute_with_personal_metadata(self.root)
        self.target = self.root / "01_manifesto" / "README.md"
        self.before = self.target.read_text(encoding="utf-8")
        strip_metadata.run(self.root, apply=True)
        self.after = self.target.read_text(encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_apply_redacts_email(self):
        # On vérifie que tout littéral présent AVANT et matchant l'e-mail
        # n'apparaît plus APRÈS, et que le marqueur de rédaction est posé.
        from audit_metadata import EMAIL_RE
        emails_before = set(EMAIL_RE.findall(self.before))
        self.assertTrue(emails_before, "Fixture cassée : aucun e-mail à rédiger.")
        for email in emails_before:
            self.assertNotIn(email, self.after)
        self.assertIn("<redacted-email>", self.after)

    def test_apply_redacts_home_path(self):
        from audit_metadata import HOME_PATH_RE
        homes_before = set(HOME_PATH_RE.findall(self.before))
        self.assertTrue(homes_before, "Fixture cassée : aucun /home/<x>/ à rédiger.")
        # findall capture le groupe 1 (le username) ; on reconstruit la chaîne complète.
        for user in homes_before:
            self.assertNotIn(f"/home/{user}/", self.after)
        self.assertIn("/home/<redacted-user>/", self.after)

    def test_apply_redacts_windows_path(self):
        from audit_metadata import WIN_USER_PATH_RE
        wins_before = set(WIN_USER_PATH_RE.findall(self.before))
        self.assertTrue(wins_before, "Fixture cassée : aucun C:\\\\Users\\\\<x>\\\\ à rédiger.")
        for user in wins_before:
            self.assertNotIn(f"C:\\Users\\{user}\\", self.after)
        self.assertIn("<redacted-user>", self.after)

    def test_apply_redacts_social_handle(self):
        from audit_metadata import SOCIAL_HANDLE_RE
        handles_before = set(SOCIAL_HANDLE_RE.findall(self.before))
        self.assertTrue(handles_before, "Fixture cassée : aucun handle social à rédiger.")
        for handle in handles_before:
            self.assertNotIn(handle, self.after)
        self.assertIn("<redacted-handle>", self.after)


class TestAuditCleanAfterStrip(unittest.TestCase):
    """Le test critique : après strip --apply, audit_metadata doit passer."""

    def test_audit_passes_after_strip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fixtures.make_clean_repo(pathlib.Path(tmp))
            _fixtures.pollute_with_personal_metadata(root)

            # Avant strip : doit échouer.
            self.assertFalse(audit_metadata.run(root).passed)

            # Strip réel.
            strip_metadata.run(root, apply=True)

            # Après strip : doit passer.
            after = audit_metadata.run(root)
            self.assertTrue(
                after.passed,
                f"Fuites résiduelles : {[f.format() for f in after.findings]}",
            )


class TestBinaryHandling(unittest.TestCase):
    def test_binary_files_are_listed_not_modified(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            blob = b"\x89PNG\r\n\x1a\nalice@example.com\x00rest"
            png = root / "image.png"
            png.write_bytes(blob)

            report = strip_metadata.run(root, apply=True)
            self.assertIn(png, report.binary_files_listed)
            # Vérifier que le fichier n'a pas été touché.
            self.assertEqual(png.read_bytes(), blob)


class TestUnchangedCount(unittest.TestCase):
    def test_clean_files_are_counted_as_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fixtures.make_clean_repo(pathlib.Path(tmp))
            report = strip_metadata.run(root, apply=False)
            self.assertEqual(len(report.text_files_modified), 0)
            self.assertGreater(report.files_unchanged, 0)


class TestMainCli(unittest.TestCase):
    def test_main_dry_run_returns_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fixtures.make_clean_repo(pathlib.Path(tmp))
            _fixtures.pollute_with_personal_metadata(root)
            rc = strip_metadata.main(["--root", str(root)])
            self.assertEqual(rc, 0)

    def test_main_apply_returns_zero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fixtures.make_clean_repo(pathlib.Path(tmp))
            _fixtures.pollute_with_personal_metadata(root)
            rc = strip_metadata.main(["--root", str(root), "--apply"])
            self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
