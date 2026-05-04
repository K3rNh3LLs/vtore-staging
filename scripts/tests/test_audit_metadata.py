"""
Tests — scripts/audit_metadata.py
==================================

Vérifient la détection des fuites de métadonnées personnelles (section
B.1) et l'absence de faux positifs sur :
    - les patterns whitelistés (`noreply@anthropic.com`, placeholders),
    - les fichiers binaires (court-circuit avant lecture),
    - le script d'audit lui-même (auto-exclusion).
"""

from __future__ import annotations

import pathlib
import tempfile
import unittest

from . import _bootstrap  # noqa: F401

import audit_metadata
from . import _fixtures


class TestCleanRepoPasses(unittest.TestCase):
    def test_clean_repo_no_findings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fixtures.make_clean_repo(pathlib.Path(tmp))
            report = audit_metadata.run(root)
            self.assertTrue(report.passed,
                            f"Faux positifs : {[f.format() for f in report.findings]}")
            self.assertGreater(report.files_scanned, 0)


class TestPersonalMetadataDetection(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = _fixtures.make_clean_repo(pathlib.Path(self.tmp.name))
        _fixtures.pollute_with_personal_metadata(self.root)
        self.report = audit_metadata.run(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_email_is_detected(self):
        names = {f.pattern_name for f in self.report.findings}
        self.assertIn("email", names)

    def test_home_path_is_detected(self):
        names = {f.pattern_name for f in self.report.findings}
        self.assertIn("home_path", names)

    def test_windows_user_path_is_detected(self):
        names = {f.pattern_name for f in self.report.findings}
        self.assertIn("windows_user_path", names)

    def test_social_handle_is_detected(self):
        names = {f.pattern_name for f in self.report.findings}
        self.assertIn("social_handle", names)


class TestWhitelistAvoidsFalsePositives(unittest.TestCase):
    def test_whitelisted_email_is_ignored(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "doc.md").write_text(
                "Contact technique : noreply@anthropic.com\n",
                encoding="utf-8",
            )
            report = audit_metadata.run(root)
            self.assertTrue(report.passed,
                            f"Whitelist non respectée : {report.findings}")


class TestBinaryFileSkipping(unittest.TestCase):
    def test_binary_extension_is_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            # Un faux PNG contenant un e-mail (qui DEVRAIT être ignoré).
            (root / "image.png").write_bytes(
                b"\x89PNG\r\n\x1a\n" + b"alice@example.com\x00" * 4
            )
            report = audit_metadata.run(root)
            self.assertTrue(report.passed)

    def test_text_with_null_bytes_is_classified_binary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            (root / "data.bin").write_bytes(
                b"alice@example.com\x00binary garbage"
            )
            report = audit_metadata.run(root)
            self.assertTrue(report.passed)


class TestSelfExclusion(unittest.TestCase):
    def test_audit_script_itself_is_skipped(self):
        # Si on pointait audit_metadata vers son propre répertoire,
        # il ne doit JAMAIS se déclencher sur ses propres patterns.
        scripts_dir = pathlib.Path(audit_metadata.__file__).parent
        report = audit_metadata.run(scripts_dir)
        # Les autres scripts (audit_core, run_audit) ne contiennent pas
        # de métadonnées personnelles non plus.
        self.assertTrue(report.passed,
                        f"Auto-exclusion défaillante : {[f.format() for f in report.findings]}")


class TestMainCli(unittest.TestCase):
    def test_main_returns_zero_on_clean_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fixtures.make_clean_repo(pathlib.Path(tmp))
            rc = audit_metadata.main(["--root", str(root)])
            self.assertEqual(rc, 0)

    def test_main_returns_one_on_polluted_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fixtures.make_clean_repo(pathlib.Path(tmp))
            _fixtures.pollute_with_personal_metadata(root)
            rc = audit_metadata.main(["--root", str(root)])
            self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
