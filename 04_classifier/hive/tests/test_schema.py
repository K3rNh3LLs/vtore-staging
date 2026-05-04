"""
Tests — 04_classifier/hive/verifier/schema.py
==============================================

Vérifient que le schéma rejette toutes les déformations du contrat
(champs manquants, types invalides, doublons, longueurs excessives,
caveat manquant pour niveau B…) et qu'il accepte le document réel
04_classifier/hive/claims.yaml.

Miroir de hive/tests/test_schema.py côté Drop 1.
"""

from __future__ import annotations

import pathlib
import unittest

from . import _bootstrap  # noqa: F401

import yaml

from verifier.schema import (  # type: ignore[import-not-found]
    Claim,
    SchemaError,
    validate_document,
    MAX_STATEMENT_LEN,
)


_CLAIMS_PATH = pathlib.Path(__file__).resolve().parent.parent / "claims.yaml"


def _minimal_claim(**overrides) -> dict:
    base = {
        "id": "test-claim",
        "level": "A",
        "statement_fr": "Un énoncé court.",
        "statement_en": "A short statement.",
        "falsification_condition": "trivial",
        "check": "contract.is_deterministic",
    }
    base.update(overrides)
    return base


def _doc(*claims) -> dict:
    return {"claims": list(claims)}


class TestRealClaimsFile(unittest.TestCase):
    def test_real_claims_yaml_validates(self):
        with _CLAIMS_PATH.open("r", encoding="utf-8") as fh:
            doc = yaml.safe_load(fh)
        claims = validate_document(doc)
        self.assertGreater(len(claims), 0)
        self.assertTrue(all(isinstance(c, Claim) for c in claims))
        # Au moins une claim niveau A et une niveau B.
        levels = {c.level for c in claims}
        self.assertEqual(levels, {"A", "B"})

    def test_real_claims_at_least_twelve_a_and_five_b(self):
        with _CLAIMS_PATH.open("r", encoding="utf-8") as fh:
            doc = yaml.safe_load(fh)
        claims = validate_document(doc)
        a = [c for c in claims if c.level == "A"]
        b = [c for c in claims if c.level == "B"]
        self.assertGreaterEqual(len(a), 12,
                                f"Attendu >= 12 claims niveau A, reçu {len(a)}.")
        self.assertGreaterEqual(len(b), 5,
                                f"Attendu >= 5 claims niveau B, reçu {len(b)}.")

    def test_all_b_claims_have_caveat(self):
        with _CLAIMS_PATH.open("r", encoding="utf-8") as fh:
            doc = yaml.safe_load(fh)
        claims = validate_document(doc)
        for c in claims:
            if c.level == "B":
                self.assertTrue(c.caveat,
                                f"Claim B '{c.id}' sans caveat.")


class TestRootStructure(unittest.TestCase):
    def test_root_must_be_mapping(self):
        with self.assertRaises(SchemaError):
            validate_document([])

    def test_root_must_have_claims_key(self):
        with self.assertRaises(SchemaError):
            validate_document({"unknown": []})

    def test_claims_must_be_list(self):
        with self.assertRaises(SchemaError):
            validate_document({"claims": {}})

    def test_claims_must_not_be_empty(self):
        with self.assertRaises(SchemaError):
            validate_document({"claims": []})


class TestRequiredFields(unittest.TestCase):
    def test_missing_id_raises(self):
        c = _minimal_claim()
        del c["id"]
        with self.assertRaises(SchemaError) as ctx:
            validate_document(_doc(c))
        self.assertIn("id", str(ctx.exception))

    def test_missing_level_raises(self):
        c = _minimal_claim()
        del c["level"]
        with self.assertRaises(SchemaError):
            validate_document(_doc(c))

    def test_missing_check_raises(self):
        c = _minimal_claim()
        del c["check"]
        with self.assertRaises(SchemaError):
            validate_document(_doc(c))


class TestFieldValues(unittest.TestCase):
    def test_invalid_level_raises(self):
        with self.assertRaises(SchemaError):
            validate_document(_doc(_minimal_claim(level="C")))

    def test_non_kebab_id_raises(self):
        for bad in ("Test_Claim", "test claim", "TestClaim", "-leading", "trailing-"):
            with self.subTest(id=bad):
                with self.assertRaises(SchemaError):
                    validate_document(_doc(_minimal_claim(id=bad)))

    def test_check_must_have_one_dot(self):
        with self.assertRaises(SchemaError):
            validate_document(_doc(_minimal_claim(check="nopath")))
        with self.assertRaises(SchemaError):
            validate_document(_doc(_minimal_claim(check="too.many.dots")))

    def test_statement_too_long_raises(self):
        long_stmt = "a" * (MAX_STATEMENT_LEN + 1)
        with self.assertRaises(SchemaError):
            validate_document(_doc(_minimal_claim(statement_fr=long_stmt)))

    def test_unknown_field_raises(self):
        with self.assertRaises(SchemaError):
            validate_document(_doc(_minimal_claim(typo_field="oops")))


class TestLevelBCaveat(unittest.TestCase):
    def test_level_b_without_caveat_raises(self):
        with self.assertRaises(SchemaError) as ctx:
            validate_document(_doc(_minimal_claim(level="B")))
        self.assertIn("caveat", str(ctx.exception))

    def test_level_b_with_caveat_passes(self):
        claims = validate_document(_doc(_minimal_claim(
            level="B",
            caveat="Suppose un classifieur honnête.",
        )))
        self.assertEqual(claims[0].caveat, "Suppose un classifieur honnête.")


class TestUniqueness(unittest.TestCase):
    def test_duplicate_id_raises(self):
        c1 = _minimal_claim(id="dup")
        c2 = _minimal_claim(id="dup")
        with self.assertRaises(SchemaError):
            validate_document(_doc(c1, c2))


class TestClaimAccessors(unittest.TestCase):
    def test_check_module_and_function(self):
        claim = validate_document(_doc(_minimal_claim(check="contract.foo_bar")))[0]
        self.assertEqual(claim.check_module, "contract")
        self.assertEqual(claim.check_function, "foo_bar")


if __name__ == "__main__":
    unittest.main(verbosity=2)
