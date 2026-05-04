"""
Schéma de validation du registre claims.yaml — Drop 2 (Classifier).

Miroir strict de hive/verifier/schema.py (Drop 1) : mêmes règles, mêmes
exceptions, même Claim dataclass. Le contrat public ne tolère pas
l'à-peu-près — chaque champ est validé, chaque longueur est bornée,
chaque doublon est rejeté à la première occurrence.

Aucune dépendance JSON Schema externe. La validation est pure Python
et s'arrête à la première violation avec un message explicite.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional


ALLOWED_LEVELS: frozenset[str] = frozenset({"A", "B"})
MAX_STATEMENT_LEN: int = 200

REQUIRED_FIELDS: tuple[str, ...] = (
    "id",
    "level",
    "statement_fr",
    "statement_en",
    "falsification_condition",
    "check",
)
OPTIONAL_FIELDS: tuple[str, ...] = ("evidence", "caveat")
ALL_FIELDS: frozenset[str] = frozenset(REQUIRED_FIELDS + OPTIONAL_FIELDS)


class SchemaError(ValueError):
    """Levée à la première violation du schéma."""


@dataclass(frozen=True)
class Claim:
    """Représentation interne d'une claim après validation."""
    id: str
    level: str
    statement_fr: str
    statement_en: str
    falsification_condition: str
    check: str
    evidence: Optional[str] = None
    caveat: Optional[str] = None

    @property
    def check_module(self) -> str:
        return self.check.split(".", 1)[0]

    @property
    def check_function(self) -> str:
        return self.check.split(".", 1)[1]


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def validate_document(document: Any) -> List[Claim]:
    """
    Valide la structure d'un document YAML chargé et renvoie la liste des
    claims sous forme typée. Lève SchemaError au premier problème détecté.
    """
    if not isinstance(document, dict):
        raise SchemaError(
            f"Le document racine doit être un mapping, reçu : {type(document).__name__}."
        )
    if "claims" not in document:
        raise SchemaError("Le document racine doit contenir la clé 'claims'.")

    raw_claims = document["claims"]
    if not isinstance(raw_claims, list):
        raise SchemaError("'claims' doit être une liste.")
    if not raw_claims:
        raise SchemaError("'claims' ne peut pas être vide.")

    claims: List[Claim] = []
    seen_ids: set[str] = set()
    for index, raw in enumerate(raw_claims):
        claim = _validate_claim(raw, index)
        if claim.id in seen_ids:
            raise SchemaError(f"Identifiant de claim dupliqué : '{claim.id}'.")
        seen_ids.add(claim.id)
        claims.append(claim)

    return claims


def _validate_claim(raw: Any, index: int) -> Claim:
    where = f"claims[{index}]"
    if not isinstance(raw, dict):
        raise SchemaError(f"{where} : doit être un mapping, reçu {type(raw).__name__}.")

    # Champs inconnus → erreur stricte (pas d'à-peu-près).
    extra = set(raw.keys()) - ALL_FIELDS
    if extra:
        raise SchemaError(f"{where} : champs inconnus {sorted(extra)}.")

    # Champs requis présents.
    missing = [f for f in REQUIRED_FIELDS if f not in raw]
    if missing:
        raise SchemaError(f"{where} : champs requis manquants {missing}.")

    # Types et valeurs.
    claim_id = raw["id"]
    if not isinstance(claim_id, str) or not claim_id:
        raise SchemaError(f"{where} : 'id' doit être une chaîne non vide.")
    if not _is_kebab_case(claim_id):
        raise SchemaError(
            f"{where} : 'id' = '{claim_id}' doit être en kebab-case "
            "(minuscules, chiffres, tirets uniquement)."
        )

    level = raw["level"]
    if level not in ALLOWED_LEVELS:
        raise SchemaError(
            f"{where} : 'level' = '{level}' invalide ; attendu un de {sorted(ALLOWED_LEVELS)}."
        )

    for field in ("statement_fr", "statement_en", "falsification_condition", "check"):
        value = raw[field]
        if not isinstance(value, str) or not value.strip():
            raise SchemaError(f"{where} : '{field}' doit être une chaîne non vide.")

    for stmt_field in ("statement_fr", "statement_en"):
        if len(raw[stmt_field]) > MAX_STATEMENT_LEN:
            raise SchemaError(
                f"{where} : '{stmt_field}' dépasse {MAX_STATEMENT_LEN} caractères "
                f"({len(raw[stmt_field])})."
            )

    check_value = raw["check"]
    if check_value.count(".") != 1:
        raise SchemaError(
            f"{where} : 'check' = '{check_value}' doit être au format 'module.function'."
        )
    module_name, func_name = check_value.split(".", 1)
    if not (module_name.isidentifier() and func_name.isidentifier()):
        raise SchemaError(
            f"{where} : 'check' = '{check_value}' contient des identifiants Python invalides."
        )

    evidence = raw.get("evidence")
    if evidence is not None and (not isinstance(evidence, str) or not evidence.strip()):
        raise SchemaError(f"{where} : 'evidence' doit être une chaîne non vide ou absent.")

    caveat = raw.get("caveat")
    if level == "B" and not caveat:
        raise SchemaError(
            f"{where} : 'caveat' est obligatoire pour les claims de niveau B."
        )
    if caveat is not None and not isinstance(caveat, str):
        raise SchemaError(f"{where} : 'caveat' doit être une chaîne.")

    return Claim(
        id=claim_id,
        level=level,
        statement_fr=raw["statement_fr"],
        statement_en=raw["statement_en"],
        falsification_condition=raw["falsification_condition"],
        check=check_value,
        evidence=evidence,
        caveat=caveat,
    )


def _is_kebab_case(value: str) -> bool:
    if not value:
        return False
    if value[0] == "-" or value[-1] == "-":
        return False
    return all(c.islower() or c.isdigit() or c == "-" for c in value)


__all__ = [
    "ALLOWED_LEVELS",
    "ALL_FIELDS",
    "Claim",
    "MAX_STATEMENT_LEN",
    "REQUIRED_FIELDS",
    "SchemaError",
    "validate_document",
]
