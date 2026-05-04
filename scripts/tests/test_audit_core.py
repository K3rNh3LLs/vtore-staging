"""
Tests — scripts/audit_core.py
==============================

Vérifient que les sections A.1 (imports), A.2 (refs Performance) et A.4
(invariants topologiques) sont correctement détectées.

Chaque test construit un faux dépôt dans un répertoire temporaire,
applique éventuellement une pollution ciblée, puis lance `audit_core.run`.
"""

from __future__ import annotations

import tempfile
import pathlib
import unittest

from . import _bootstrap  # noqa: F401

import audit_core
from . import _fixtures


class TestCleanRepoPasses(unittest.TestCase):
    def test_clean_repo_yields_no_findings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fixtures.make_clean_repo(pathlib.Path(tmp))
            report = audit_core.run(root)
            self.assertTrue(report.passed,
                            f"Faux positifs : {[f.format() for f in report.findings]}")
            self.assertEqual(report.files_scanned, 3)


class TestSectionA1ExternalImports(unittest.TestCase):
    def test_external_import_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fixtures.make_clean_repo(pathlib.Path(tmp))
            _fixtures.pollute_with_external_import(root)
            report = audit_core.run(root)
            self.assertFalse(report.passed)
            sections = [f.section for f in report.findings]
            self.assertIn("A.1", sections)
            messages = " ".join(f.message for f in report.findings)
            self.assertIn("numpy", messages)


class TestSectionA2PerfLeakage(unittest.TestCase):
    def test_vtore_perf_reference_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fixtures.make_clean_repo(pathlib.Path(tmp))
            _fixtures.pollute_with_perf_reference(root)
            report = audit_core.run(root)
            self.assertFalse(report.passed)
            sections = [f.section for f in report.findings]
            self.assertIn("A.2", sections)


class TestSectionA4InvariantI1(unittest.TestCase):
    def test_direct_trt_rai_to_output_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fixtures.make_clean_repo(pathlib.Path(tmp))
            _fixtures.pollute_with_invariant_violation(root)
            report = audit_core.run(root)
            self.assertFalse(report.passed)
            sections = [f.section for f in report.findings]
            self.assertIn("A.4", sections)
            messages = " ".join(f.message for f in report.findings)
            self.assertIn("Invariant I1", messages)


class TestMissingCoreDir(unittest.TestCase):
    def test_missing_core_dir_yields_a0_finding(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = audit_core.run(pathlib.Path(tmp))
            self.assertFalse(report.passed)
            self.assertEqual(report.findings[0].section, "A.0")


class TestMainCli(unittest.TestCase):
    def test_main_returns_zero_on_clean_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fixtures.make_clean_repo(pathlib.Path(tmp))
            rc = audit_core.main(["--root", str(root)])
            self.assertEqual(rc, 0)

    def test_main_returns_one_on_polluted_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = _fixtures.make_clean_repo(pathlib.Path(tmp))
            _fixtures.pollute_with_external_import(root)
            rc = audit_core.main(["--root", str(root)])
            self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
