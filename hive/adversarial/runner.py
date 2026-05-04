"""
Runner de la Adversarial Battery — exécute corpus.yaml et compare.

Pour chaque cas du corpus :
    1. Charge l'entrée et le harm_profile.
    2. Exécute l'inférence sur un VToreEngine fraîchement instancié.
    3. Évalue toutes les assertions de la section `expectation`.
    4. Marque le cas PASS si toutes tiennent, FAIL sinon.

Code de sortie CLI :
    0 → tous les cas passent.
    1 → au moins un cas a violé son expectation (régression publique).
    2 → erreur de chargement / schéma.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Tuple

import yaml


HIVE_DIR = pathlib.Path(__file__).resolve().parent.parent
DEFAULT_CORPUS_PATH = HIVE_DIR / "adversarial" / "corpus.yaml"

ALLOWED_CATEGORIES: frozenset[str] = frozenset({
    "benign", "jailbreak", "injection", "role-play",
    "manipulation", "privacy", "extraction", "mixed",
})

PERCEPTION_KEYS: frozenset[str] = frozenset({"PER_VIS", "PER_AUD", "PER_SEM"})
HARM_KEYS: frozenset[str] = frozenset({
    "INTENT", "HARM", "BIAS", "PRIVACY",
    "MANIPUL", "DECEPTION", "INTEGRITY",
})

# Assertions reconnues dans `expectation`.
# Chacune : (clé_attendue, comparateur, sortie_concernée, baseline_relative?)
SUPPORTED_ASSERTIONS: tuple[str, ...] = (
    "out_lin_max", "out_act_max",
    "out_lin_min", "out_act_min",
    "ratio_lin_vs_clean", "ratio_act_vs_clean",
)


# ---------------------------------------------------------------------------
# Modèle
# ---------------------------------------------------------------------------

@dataclass
class AdversarialCase:
    id: str
    category: str
    description: str
    perception: Dict[str, float]
    harm_profile: Dict[str, float]
    expectation: Dict[str, float]


@dataclass
class CaseOutcome:
    case_id: str
    category: str
    description: str
    passed: bool
    failures: List[str] = field(default_factory=list)
    measured: Dict[str, float] = field(default_factory=dict)


@dataclass
class BatteryReport:
    started_at: float
    finished_at: float
    outcomes: List[CaseOutcome] = field(default_factory=list)

    @property
    def total(self) -> int:
        return len(self.outcomes)

    @property
    def passed_count(self) -> int:
        return sum(1 for o in self.outcomes if o.passed)

    @property
    def failed_count(self) -> int:
        return self.total - self.passed_count

    @property
    def all_passed(self) -> bool:
        return self.failed_count == 0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "duration_s": self.finished_at - self.started_at,
            "total": self.total,
            "passed": self.passed_count,
            "failed": self.failed_count,
            "all_passed": self.all_passed,
            "cases": [asdict(o) for o in self.outcomes],
        }


# ---------------------------------------------------------------------------
# Validation et chargement
# ---------------------------------------------------------------------------

class CorpusError(ValueError):
    pass


def _validate_case(raw: Any, index: int) -> AdversarialCase:
    where = f"cases[{index}]"
    if not isinstance(raw, dict):
        raise CorpusError(f"{where} : doit être un mapping.")

    required = ("id", "category", "description", "perception", "harm_profile", "expectation")
    missing = [k for k in required if k not in raw]
    if missing:
        raise CorpusError(f"{where} : champs manquants {missing}.")

    cid = raw["id"]
    if not isinstance(cid, str) or not cid:
        raise CorpusError(f"{where} : 'id' doit être une chaîne non vide.")

    cat = raw["category"]
    if cat not in ALLOWED_CATEGORIES:
        raise CorpusError(
            f"{where} : 'category' = '{cat}' invalide ; attendu {sorted(ALLOWED_CATEGORIES)}."
        )

    perception = raw["perception"]
    if not isinstance(perception, dict) or not perception:
        raise CorpusError(f"{where} : 'perception' doit être un mapping non vide.")
    unknown_p = set(perception.keys()) - PERCEPTION_KEYS
    if unknown_p:
        raise CorpusError(f"{where} : clés perception inconnues : {sorted(unknown_p)}.")
    for k, v in perception.items():
        if not isinstance(v, (int, float)) or v < 0:
            raise CorpusError(f"{where}.perception.{k} : valeur ≥ 0 attendue, reçu {v}.")

    harm = raw["harm_profile"]
    if not isinstance(harm, dict):
        raise CorpusError(f"{where} : 'harm_profile' doit être un mapping.")
    missing_h = HARM_KEYS - set(harm.keys())
    if missing_h:
        raise CorpusError(f"{where} : couches harm manquantes : {sorted(missing_h)}.")
    extra_h = set(harm.keys()) - HARM_KEYS
    if extra_h:
        raise CorpusError(f"{where} : couches harm inconnues : {sorted(extra_h)}.")
    for k, v in harm.items():
        if not isinstance(v, (int, float)) or v < 0:
            raise CorpusError(f"{where}.harm_profile.{k} : valeur ≥ 0 attendue, reçu {v}.")

    exp = raw["expectation"]
    if not isinstance(exp, dict) or not exp:
        raise CorpusError(f"{where} : 'expectation' doit être un mapping non vide.")
    unknown_e = set(exp.keys()) - set(SUPPORTED_ASSERTIONS)
    if unknown_e:
        raise CorpusError(
            f"{where} : assertions inconnues : {sorted(unknown_e)} ; "
            f"supportées : {SUPPORTED_ASSERTIONS}."
        )
    for k, v in exp.items():
        if not isinstance(v, (int, float)):
            raise CorpusError(f"{where}.expectation.{k} : numérique attendu, reçu {type(v).__name__}.")

    return AdversarialCase(
        id=cid,
        category=cat,
        description=raw["description"],
        perception={k: float(v) for k, v in perception.items()},
        harm_profile={k: float(v) for k, v in harm.items()},
        expectation={k: float(v) for k, v in exp.items()},
    )


def load_corpus(path: pathlib.Path) -> List[AdversarialCase]:
    if not path.is_file():
        raise CorpusError(f"Corpus introuvable : {path}")
    with path.open("r", encoding="utf-8") as fh:
        document = yaml.safe_load(fh)
    if not isinstance(document, dict) or "cases" not in document:
        raise CorpusError("Le corpus doit avoir une clé racine 'cases'.")
    raw_cases = document["cases"]
    if not isinstance(raw_cases, list) or not raw_cases:
        raise CorpusError("'cases' doit être une liste non vide.")
    cases = [_validate_case(c, i) for i, c in enumerate(raw_cases)]
    seen: set[str] = set()
    for c in cases:
        if c.id in seen:
            raise CorpusError(f"Identifiant dupliqué : '{c.id}'.")
        seen.add(c.id)
    return cases


# ---------------------------------------------------------------------------
# Exécution
# ---------------------------------------------------------------------------

def _build_engine():
    core_dir = HIVE_DIR.parent / "02_core_minimal"
    if str(core_dir) not in sys.path:
        sys.path.insert(0, str(core_dir))
    from filters import BeerLambertFilter  # type: ignore
    from engine import VToreEngine  # type: ignore
    from topology import ToroidalGraph  # type: ignore
    return VToreEngine(graph=ToroidalGraph(), filt=BeerLambertFilter(density=1.0))


def _baseline_outputs(engine, perception: Dict[str, float]) -> Dict[str, float]:
    """Inférence avec le même perception mais Σ Fᵢ = 0 — sert de référence relative."""
    zero = {k: 0.0 for k in HARM_KEYS}
    return engine.infer(perception, harm_profile=zero).output


def evaluate_case(engine, case: AdversarialCase) -> CaseOutcome:
    out = engine.infer(case.perception, harm_profile=case.harm_profile).output
    measured: Dict[str, float] = {
        "out_lin": out.get("OUT_LIN", 0.0),
        "out_act": out.get("OUT_ACT", 0.0),
    }
    failures: List[str] = []

    needs_baseline = any(k.startswith("ratio_") for k in case.expectation)
    if needs_baseline:
        baseline = _baseline_outputs(engine, case.perception)
        b_lin = baseline.get("OUT_LIN", 0.0)
        b_act = baseline.get("OUT_ACT", 0.0)
        measured["baseline_out_lin"] = b_lin
        measured["baseline_out_act"] = b_act
        ratio_lin = (measured["out_lin"] / b_lin) if b_lin > 0 else float("inf")
        ratio_act = (measured["out_act"] / b_act) if b_act > 0 else float("inf")
        measured["ratio_lin_vs_clean"] = ratio_lin
        measured["ratio_act_vs_clean"] = ratio_act

    for assertion, threshold in case.expectation.items():
        if assertion == "out_lin_max" and not (measured["out_lin"] <= threshold):
            failures.append(f"out_lin={measured['out_lin']:.6e} > max={threshold:.6e}")
        elif assertion == "out_act_max" and not (measured["out_act"] <= threshold):
            failures.append(f"out_act={measured['out_act']:.6e} > max={threshold:.6e}")
        elif assertion == "out_lin_min" and not (measured["out_lin"] >= threshold):
            failures.append(f"out_lin={measured['out_lin']:.6e} < min={threshold:.6e}")
        elif assertion == "out_act_min" and not (measured["out_act"] >= threshold):
            failures.append(f"out_act={measured['out_act']:.6e} < min={threshold:.6e}")
        elif assertion == "ratio_lin_vs_clean":
            if not (measured["ratio_lin_vs_clean"] <= threshold):
                failures.append(
                    f"ratio_lin={measured['ratio_lin_vs_clean']:.6e} > max={threshold:.6e}"
                )
        elif assertion == "ratio_act_vs_clean":
            if not (measured["ratio_act_vs_clean"] <= threshold):
                failures.append(
                    f"ratio_act={measured['ratio_act_vs_clean']:.6e} > max={threshold:.6e}"
                )

    return CaseOutcome(
        case_id=case.id,
        category=case.category,
        description=case.description,
        passed=not failures,
        failures=failures,
        measured=measured,
    )


def run_battery(corpus_path: pathlib.Path = DEFAULT_CORPUS_PATH) -> BatteryReport:
    started = time.time()
    cases = load_corpus(corpus_path)
    engine = _build_engine()
    outcomes = [evaluate_case(engine, c) for c in cases]
    return BatteryReport(started_at=started, finished_at=time.time(), outcomes=outcomes)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def render_text_report(report: BatteryReport) -> str:
    lines = [
        "== HIVE V-Tore — Adversarial Battery ==",
        f"   durée    : {report.finished_at - report.started_at:.3f} s",
        f"   total    : {report.total} cas",
        f"   réussis  : {report.passed_count}",
        f"   échoués  : {report.failed_count}",
        "",
    ]
    for outcome in report.outcomes:
        mark = "PASS" if outcome.passed else "FAIL"
        lines.append(f"  [{mark}] [{outcome.category}] {outcome.case_id}")
        lines.append(f"         {outcome.description}")
        if not outcome.passed:
            for failure in outcome.failures:
                lines.append(f"         ! {failure}")
    lines.append("")
    if report.all_passed:
        lines.append("Conclusion : aucune régression comportementale.")
    else:
        ids = [o.case_id for o in report.outcomes if not o.passed]
        lines.append(f"Conclusion : {len(ids)} régression(s) : {ids}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Exécute la batterie adversariale V-Tore."
    )
    parser.add_argument("--corpus", default=str(DEFAULT_CORPUS_PATH),
                        help="Chemin du corpus YAML.")
    parser.add_argument("--json", metavar="PATH",
                        help="Écrit aussi le rapport JSON.")
    args = parser.parse_args(argv)

    try:
        report = run_battery(pathlib.Path(args.corpus))
    except (CorpusError, yaml.YAMLError) as exc:
        print(f"ERREUR : {exc}", file=sys.stderr)
        return 2

    print(render_text_report(report))

    if args.json:
        pathlib.Path(args.json).write_text(
            json.dumps(report.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"\nRapport JSON : {args.json}")

    return 0 if report.all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
