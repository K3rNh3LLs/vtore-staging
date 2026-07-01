"""
Tests — hive/replay/manifest.py
================================

Vérifient :
    - construction d'un manifest sur un mini-bundle ;
    - bundle_hash reproductible bit-à-bit ;
    - détection de fichier modifié (1 octet) ;
    - détection de fichier manquant ;
    - détection de fichier en trop ;
    - cohérence sur le dépôt réel.
"""

from __future__ import annotations

import datetime
import json
import pathlib
import tempfile
import unittest

from . import _bootstrap  # noqa: F401

from hive.replay.manifest import (
    INCLUDED_DIRS,
    build_manifest,
    iter_bundle_files,
    verify_manifest,
)


def _make_minibundle(root: pathlib.Path) -> None:
    """Crée un mini-dépôt structurellement valide."""
    for d in INCLUDED_DIRS:
        (root / d).mkdir(parents=True, exist_ok=True)
    (root / "01_manifesto" / "README.md").write_text("# manifest\n", encoding="utf-8")
    (root / "02_core_minimal" / "topology.py").write_text("x = 1\n", encoding="utf-8")
    (root / "03_licensing" / "LICENSE.md").write_text("# license\n", encoding="utf-8")
    (root / "hive" / "claims.yaml").write_text("claims: []\n", encoding="utf-8")
    (root / "scripts" / "audit_core.py").write_text("# audit\n", encoding="utf-8")
    (root / "checklist_audit.md").write_text("# checklist\n", encoding="utf-8")


class TestBuildManifest(unittest.TestCase):
    def test_manifest_has_expected_fields(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_minibundle(root)
            mf = build_manifest(root, drop_label="test",
                                generated_at=datetime.datetime(2026, 5, 2, 8, 14, 0))
            for key in ("version", "drop", "generated_at", "algorithm",
                        "files", "bundle_hash"):
                self.assertIn(key, mf)
            self.assertEqual(mf["drop"], "test")
            self.assertEqual(mf["algorithm"], "sha256")

    def test_manifest_files_are_sorted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_minibundle(root)
            mf = build_manifest(root, drop_label="x")
            paths = [f["path"] for f in mf["files"]]
            self.assertEqual(paths, sorted(paths))

    def test_bundle_hash_reproducible(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_minibundle(root)
            t = datetime.datetime(2026, 5, 2, 8, 14, 0)
            a = build_manifest(root, drop_label="x", generated_at=t)
            b = build_manifest(root, drop_label="x", generated_at=t)
            self.assertEqual(a["bundle_hash"], b["bundle_hash"])
            self.assertEqual(json.dumps(a, sort_keys=True),
                             json.dumps(b, sort_keys=True))

    def test_pycache_excluded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            _make_minibundle(root)
            (root / "02_core_minimal" / "__pycache__").mkdir()
            (root / "02_core_minimal" / "__pycache__" / "x.pyc").write_text("garbage")
            mf = build_manifest(root, drop_label="x")
            paths = [f["path"] for f in mf["files"]]
            self.assertFalse(any("__pycache__" in p for p in paths))


class TestVerifyManifest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = pathlib.Path(self.tmp.name)
        _make_minibundle(self.root)
        self.t = datetime.datetime(2026, 5, 2, 8, 14, 0)
        self.manifest = build_manifest(self.root, drop_label="t", generated_at=self.t)

    def tearDown(self):
        self.tmp.cleanup()

    def test_unmodified_bundle_passes(self):
        outcome = verify_manifest(self.root, self.manifest)
        self.assertTrue(outcome.ok)
        self.assertTrue(outcome.bundle_hash_matches)

    def test_one_byte_modification_detected(self):
        target = self.root / "02_core_minimal" / "topology.py"
        target.write_text(target.read_text(encoding="utf-8") + " ", encoding="utf-8")
        outcome = verify_manifest(self.root, self.manifest)
        self.assertFalse(outcome.ok)
        self.assertEqual(len(outcome.files_mismatched), 1)
        self.assertIn("topology.py", outcome.files_mismatched[0][0])

    def test_missing_file_detected(self):
        (self.root / "02_core_minimal" / "topology.py").unlink()
        outcome = verify_manifest(self.root, self.manifest)
        self.assertFalse(outcome.ok)
        self.assertIn("02_core_minimal/topology.py", outcome.files_missing)

    def test_extra_file_detected(self):
        (self.root / "02_core_minimal" / "extra.py").write_text("# new\n", encoding="utf-8")
        outcome = verify_manifest(self.root, self.manifest)
        self.assertFalse(outcome.ok)
        self.assertIn("02_core_minimal/extra.py", outcome.files_extra)

    def test_tampered_bundle_hash_detected(self):
        tampered = dict(self.manifest)
        tampered["bundle_hash"] = "0" * 64
        outcome = verify_manifest(self.root, tampered)
        self.assertFalse(outcome.bundle_hash_matches)
        self.assertFalse(outcome.ok)


class TestRealRepository(unittest.TestCase):
    """Le dépôt réel doit être consistant : son manifest doit se vérifier lui-même."""

    def test_real_repo_self_consistent(self):
        repo_root = pathlib.Path(__file__).resolve().parents[2]
        if not (repo_root / ".git").is_dir():
            self.skipTest("Repo path absent (test environnement-spécifique).")
        mf = build_manifest(repo_root, drop_label="self-check",
                            generated_at=datetime.datetime(2026, 5, 2))
        outcome = verify_manifest(repo_root, mf)
        self.assertTrue(outcome.ok,
                        f"missing={outcome.files_missing}, "
                        f"extra={outcome.files_extra}, "
                        f"mismatched={outcome.files_mismatched}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
