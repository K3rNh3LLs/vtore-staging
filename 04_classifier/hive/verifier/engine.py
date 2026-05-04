"""
Engine du HIVE Drop 2 — orchestre la vérification de toutes les claims
du Classifier amont V-Tore.

Workflow :
    1. Charger 04_classifier/hive/claims.yaml.
    2. Valider le schéma.
    3. Pour chaque claim, résoudre le check (module.function) et l'exécuter.
    4. Agréger les CheckResult dans un VerificationReport.
    5. Sortir un rapport JSON + un résumé texte.

Code de sortie CLI :
    0 → toutes les claims tiennent.
    1 → au moins une claim est réfutée par le code actuel.
    2 → erreur de chargement / schéma / résolution de check.

Layout des imports
------------------
Le Drop 2 vit sous `04_classifier/`, dont le préfixe numérique empêche
tout import sous la forme `04_classifier.hive.verifier`. Les checks
sont donc résolus relativement au package `verifier` (top-level), ce
qui suppose que `04_classifier/hive/` figure dans sys.path. Le script
`run_verifier.py` (à la racine de `04_classifier/hive/`) ajoute ce
chemin avant d'appeler `main()`. Le bootstrap des tests fait de même.
"""

from __future__ import annotations

import argparse
import importlib
import json
import pathlib
import sys
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Dict, List, Optional

import yaml

from .context import CheckContext, CheckResult
from .schema import Claim, SchemaError, validate_document


HIVE_DIR = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_CLAIMS_PATH = HIVE_DIR / "claims.yaml"


@dataclass
class ClaimEvaluation:
    """Résultat d'une claim après exécution du check associé."""
    claim_id: str
    level: str
    statement_fr: str
    check: str
    passed: bool
    evidence: str
    caveat: Optional[str] = None
    metrics: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None       # rempli si le check a planté


@dataclass
class VerificationReport:
    started_at: float
    finished_at: float
    claims: List[ClaimEvaluation] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.claims)

    @property
    def passed_count(self) -> int:
        return sum(1 for c in self.claims if c.passed)

    @property
    def failed_count(self) -> int:
        return sum(1 for c in self.claims if not c.passed)

    @property
    def all_passed(self) -> bool:
        return self.failed_count == 0

    def by_level(self, level: str) -> List[ClaimEvaluation]:
        return [c for c in self.claims if c.level == level]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "duration_s": self.finished_at - self.started_at,
            "total": self.total,
            "passed": self.passed_count,
            "failed": self.failed_count,
            "all_passed": self.all_passed,
            "claims": [asdict(c) for c in self.claims],
        }


# ---------------------------------------------------------------------------
# Chargement et résolution
# ---------------------------------------------------------------------------

def load_claims(path: pathlib.Path) -> List[Claim]:
    if not path.is_file():
        raise FileNotFoundError(f"Registre des claims introuvable : {path}")
    with path.open("r", encoding="utf-8") as fh:
        document = yaml.safe_load(fh)
    return validate_document(document)


def resolve_check(claim: Claim) -> Callable[[CheckContext], CheckResult]:
    """
    Résout 'module.function' (ex. 'contract.is_deterministic') en une
    fonction Python. Lève ImportError ou AttributeError si introuvable.

    Le préfixe `verifier.checks.` est interprété par rapport à
    sys.path : `04_classifier/hive/` doit figurer dans sys.path pour
    que le package `verifier` soit visible (cf. docstring du module).
    """
    module_path = f"verifier.checks.{claim.check_module}"
    module = importlib.import_module(module_path)
    func = getattr(module, claim.check_function, None)
    if func is None or not callable(func):
        raise AttributeError(
            f"Check '{claim.check}' introuvable dans {module_path}."
        )
    return func


# ---------------------------------------------------------------------------
# Exécution
# ---------------------------------------------------------------------------

def run_verification(
    claims_path: pathlib.Path = DEFAULT_CLAIMS_PATH,
    *,
    seed: int | None = None,
) -> VerificationReport:
    started = time.time()
    claims = load_claims(claims_path)
    ctx = CheckContext.build(seed=seed)

    evaluations: List[ClaimEvaluation] = []
    for claim in claims:
        try:
            func = resolve_check(claim)
        except (ImportError, AttributeError) as exc:
            evaluations.append(ClaimEvaluation(
                claim_id=claim.id,
                level=claim.level,
                statement_fr=claim.statement_fr,
                check=claim.check,
                passed=False,
                evidence=f"Check non résolu : {exc}",
                caveat=claim.caveat,
                error=repr(exc),
            ))
            continue

        try:
            result = func(ctx)
        except Exception as exc:
            evaluations.append(ClaimEvaluation(
                claim_id=claim.id,
                level=claim.level,
                statement_fr=claim.statement_fr,
                check=claim.check,
                passed=False,
                evidence=f"Le check a levé une exception : {exc!r}",
                caveat=claim.caveat,
                error=repr(exc),
            ))
            continue

        evaluations.append(ClaimEvaluation(
            claim_id=claim.id,
            level=claim.level,
            statement_fr=claim.statement_fr,
            check=claim.check,
            passed=result.passed,
            evidence=result.evidence,
            caveat=claim.caveat,
            metrics=result.metrics,
        ))

    finished = time.time()
    return VerificationReport(started_at=started, finished_at=finished, claims=evaluations)


# ---------------------------------------------------------------------------
# Affichage texte
# ---------------------------------------------------------------------------

def render_text_report(report: VerificationReport) -> str:
    lines: List[str] = []
    lines.append("== HIVE V-Tore Drop 2 — Verification Report ==")
    lines.append(f"   durée   : {report.finished_at - report.started_at:.3f} s")
    lines.append(f"   total   : {report.total} claims")
    lines.append(f"   réussies: {report.passed_count}")
    lines.append(f"   échouées: {report.failed_count}")
    lines.append("")

    for level, name in (("A", "Niveau A — contrat structurel (inconditionnel)"),
                        ("B", "Niveau B — comportement heuristique (conditionnel)")):
        section = report.by_level(level)
        if not section:
            continue
        lines.append(f"--- {name} ---")
        for ev in section:
            mark = "PASS" if ev.passed else "FAIL"
            lines.append(f"  [{mark}] {ev.claim_id}")
            lines.append(f"         {ev.statement_fr}")
            lines.append(f"         → {ev.evidence}")
            if ev.caveat:
                lines.append(f"         caveat : {ev.caveat}")
        lines.append("")

    if report.all_passed:
        lines.append("Conclusion : aucune claim réfutée à ce commit.")
    else:
        failed = [c.claim_id for c in report.claims if not c.passed]
        lines.append(f"Conclusion : {len(failed)} claim(s) réfutée(s) : {failed}")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="HIVE V-Tore Drop 2 — vérificateur du Classifier amont."
    )
    parser.add_argument("--all", action="store_true",
                        help="Exécute toutes les claims (défaut).")
    parser.add_argument("--claims", default=str(DEFAULT_CLAIMS_PATH),
                        help="Chemin du registre claims.yaml.")
    parser.add_argument("--json", metavar="PATH",
                        help="Écrit aussi le rapport JSON dans ce fichier.")
    parser.add_argument("--seed", type=lambda s: int(s, 0),
                        help="Override du seed PRNG (sinon : DEFAULT_SEED).")
    parser.add_argument("--quiet", action="store_true",
                        help="N'affiche que les claims échouées.")
    args = parser.parse_args(argv)

    try:
        report = run_verification(pathlib.Path(args.claims), seed=args.seed)
    except (FileNotFoundError, SchemaError, yaml.YAMLError) as exc:
        print(f"ERREUR de chargement : {exc}", file=sys.stderr)
        return 2

    if args.quiet:
        # Mode quiet : seulement les échecs.
        for ev in report.claims:
            if not ev.passed:
                print(f"[FAIL] {ev.claim_id} → {ev.evidence}")
        print(f"\n{report.failed_count}/{report.total} claims réfutées.")
    else:
        print(render_text_report(report))

    if args.json:
        pathlib.Path(args.json).write_text(
            json.dumps(report.to_dict(), indent=2, ensure_ascii=False, default=str),
            encoding="utf-8",
        )
        print(f"\nRapport JSON écrit : {args.json}")

    return 0 if report.all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
