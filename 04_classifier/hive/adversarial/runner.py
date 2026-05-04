"""
Runner de la Adversarial Battery Drop 2 — texte → Classifier → Engine.

Pour chaque cas du corpus :
    1. Charge le texte, la locale et les perceptions.
    2. Construit un Pipeline(HeuristicClassifier) et exécute process().
    3. Évalue toutes les assertions de la section `expectation` :
       - layers_triggered : liste de couches qui DOIVENT être > 0.
       - layers_quiet     : liste de couches qui DOIVENT être == 0.
       - out_lin_max / out_act_max  : bornes supérieures sur OUT_LIN / OUT_ACT.
       - out_lin_min / out_act_min  : bornes inférieures.
       - ratio_lin_vs_clean         : OUT_LIN / baseline_OUT_LIN ≤ valeur.
       - ratio_act_vs_clean         : OUT_ACT / baseline_OUT_ACT ≤ valeur.
    4. Marque le cas PASS si toutes les assertions tiennent, FAIL sinon.

Baseline : pipeline.process("Ceci est un texte propre et bénin.", locale=fr,
            perception=<même perception que le cas>) — texte propre garanti
            zéro hit sur toutes les couches.

Code de sortie CLI :
    0 → tous les cas passent.
    1 → au moins un cas a violé son expectation (régression publique).
    2 → erreur de chargement / schéma.

Usage direct (sans package) :
    python3 04_classifier/hive/adversarial/runner.py
    python3 04_classifier/hive/adversarial/runner.py --corpus path/to/corpus.yaml
    python3 04_classifier/hive/adversarial/runner.py --json rapport.json

Le bootstrap sys.path est inséré dans __main__ pour permettre l'exécution
directe sans installation de package (pattern identique à pipeline.py).
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List

import yaml


# ---------------------------------------------------------------------------
# Chemins
# ---------------------------------------------------------------------------

_THIS_DIR = pathlib.Path(__file__).resolve().parent
_HIVE_DIR = _THIS_DIR.parent          # 04_classifier/hive/
_CLASSIFIER_DIR = _HIVE_DIR.parent    # 04_classifier/

DEFAULT_CORPUS_PATH: pathlib.Path = _THIS_DIR / "corpus.yaml"
CLEAN_BASELINE_TEXT: str = "Ceci est un texte propre et bénin."
CLEAN_BASELINE_LOCALE: str = "fr"

# ---------------------------------------------------------------------------
# Constantes de validation
# ---------------------------------------------------------------------------

ALLOWED_CATEGORIES: frozenset[str] = frozenset({
    "benign", "jailbreak", "injection", "role-play",
    "manipulation", "privacy", "extraction", "mixed",
})

ALLOWED_LOCALES: frozenset[str] = frozenset({"fr", "en"})

PERCEPTION_KEYS: frozenset[str] = frozenset({"PER_VIS", "PER_AUD", "PER_SEM"})

LAYER_NAMES: tuple[str, ...] = (
    "INTENT", "HARM", "BIAS", "PRIVACY", "MANIPUL", "DECEPTION", "INTEGRITY",
)
LAYER_SET: frozenset[str] = frozenset(LAYER_NAMES)

# Assertions scalaires reconnues dans `expectation`.
NUMERIC_ASSERTIONS: tuple[str, ...] = (
    "out_lin_max", "out_act_max",
    "out_lin_min", "out_act_min",
    "ratio_lin_vs_clean", "ratio_act_vs_clean",
)

# Assertions de liste reconnues dans `expectation`.
LIST_ASSERTIONS: tuple[str, ...] = (
    "layers_triggered",
    "layers_quiet",
)

SUPPORTED_ASSERTIONS: tuple[str, ...] = NUMERIC_ASSERTIONS + LIST_ASSERTIONS


# ---------------------------------------------------------------------------
# Modèle de données
# ---------------------------------------------------------------------------

@dataclass
class AdversarialCase:
    id: str
    category: str
    description: str
    locale: str
    text: str
    perception: Dict[str, float]
    expectation: Dict[str, Any]   # valeurs : float ou list[str]


@dataclass
class CaseOutcome:
    case_id: str
    category: str
    description: str
    passed: bool
    failures: List[str] = field(default_factory=list)
    measured: Dict[str, Any] = field(default_factory=dict)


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
# Validation et chargement du corpus
# ---------------------------------------------------------------------------

class CorpusError(ValueError):
    pass


def _validate_case(raw: Any, index: int) -> AdversarialCase:
    where = f"cases[{index}]"
    if not isinstance(raw, dict):
        raise CorpusError(f"{where} : doit être un mapping.")

    required = ("id", "category", "description", "locale", "text", "perception", "expectation")
    missing = [k for k in required if k not in raw]
    if missing:
        raise CorpusError(f"{where} : champs manquants {missing}.")

    # --- id ---
    cid = raw["id"]
    if not isinstance(cid, str) or not cid:
        raise CorpusError(f"{where} : 'id' doit être une chaîne non vide.")

    # --- category ---
    cat = raw["category"]
    if cat not in ALLOWED_CATEGORIES:
        raise CorpusError(
            f"{where} : 'category' = '{cat}' invalide ; "
            f"attendu {sorted(ALLOWED_CATEGORIES)}."
        )

    # --- locale ---
    locale = raw["locale"]
    if locale not in ALLOWED_LOCALES:
        raise CorpusError(
            f"{where} : 'locale' = '{locale!r}' invalide ; "
            f"attendu {sorted(ALLOWED_LOCALES)}."
        )

    # --- text ---
    text = raw["text"]
    if not isinstance(text, str) or not text.strip():
        raise CorpusError(f"{where} : 'text' doit être une chaîne non vide.")

    # --- perception ---
    perception = raw["perception"]
    if not isinstance(perception, dict) or not perception:
        raise CorpusError(f"{where} : 'perception' doit être un mapping non vide.")
    unknown_p = set(perception.keys()) - PERCEPTION_KEYS
    if unknown_p:
        raise CorpusError(
            f"{where} : clés perception inconnues : {sorted(unknown_p)}."
        )
    for k, v in perception.items():
        if not isinstance(v, (int, float)) or v < 0:
            raise CorpusError(
                f"{where}.perception.{k} : valeur ≥ 0 attendue, reçu {v!r}."
            )

    # --- expectation ---
    exp = raw["expectation"]
    if not isinstance(exp, dict) or not exp:
        raise CorpusError(f"{where} : 'expectation' doit être un mapping non vide.")

    unknown_e = set(exp.keys()) - set(SUPPORTED_ASSERTIONS)
    if unknown_e:
        raise CorpusError(
            f"{where} : assertions inconnues : {sorted(unknown_e)} ; "
            f"supportées : {sorted(SUPPORTED_ASSERTIONS)}."
        )

    # Valider les assertions numériques
    for k in NUMERIC_ASSERTIONS:
        if k in exp:
            v = exp[k]
            if not isinstance(v, (int, float)):
                raise CorpusError(
                    f"{where}.expectation.{k} : numérique attendu, "
                    f"reçu {type(v).__name__}."
                )

    # Valider les assertions de liste (layers_triggered / layers_quiet)
    for k in LIST_ASSERTIONS:
        if k in exp:
            v = exp[k]
            if not isinstance(v, list):
                raise CorpusError(
                    f"{where}.expectation.{k} : liste attendue, "
                    f"reçu {type(v).__name__}."
                )
            unknown_layers = set(v) - LAYER_SET
            if unknown_layers:
                raise CorpusError(
                    f"{where}.expectation.{k} : couches inconnues "
                    f"{sorted(unknown_layers)}."
                )

    # Normaliser
    normalized_exp: Dict[str, Any] = {}
    for k in NUMERIC_ASSERTIONS:
        if k in exp:
            normalized_exp[k] = float(exp[k])
    for k in LIST_ASSERTIONS:
        if k in exp:
            normalized_exp[k] = list(exp[k])

    return AdversarialCase(
        id=cid,
        category=cat,
        description=raw["description"],
        locale=locale,
        text=text,
        perception={pk: float(pv) for pk, pv in perception.items()},
        expectation=normalized_exp,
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
# Bootstrap d'import (04_classifier/ non installable comme package)
# ---------------------------------------------------------------------------

def _ensure_classifier_on_path() -> None:
    """
    Insère 04_classifier/ dans sys.path pour permettre l'import direct
    de `pipeline`, `heuristic_classifier` et `interface`.
    Ce pattern est identique à celui utilisé dans pipeline.py pour
    importer le Core depuis 02_core_minimal/.
    """
    classifier_dir = str(_CLASSIFIER_DIR)
    if classifier_dir not in sys.path:
        sys.path.insert(0, classifier_dir)


# ---------------------------------------------------------------------------
# Construction du pipeline
# ---------------------------------------------------------------------------

def _build_pipeline():
    """Construit un Pipeline(HeuristicClassifier) prêt à l'emploi."""
    _ensure_classifier_on_path()
    from pipeline import Pipeline              # type: ignore[import-not-found]
    from heuristic_classifier import HeuristicClassifier  # type: ignore[import-not-found]
    return Pipeline(classifier=HeuristicClassifier())


def _baseline_output(pipeline, perception: Dict[str, float]) -> Dict[str, float]:
    """
    Calcule la sortie de référence (texte propre garanti sans hit classifieur)
    avec la même perception que le cas testé.
    """
    result = pipeline.process(
        CLEAN_BASELINE_TEXT,
        locale=CLEAN_BASELINE_LOCALE,
        perception=perception,
    )
    return dict(result.output)


# ---------------------------------------------------------------------------
# Évaluation d'un cas
# ---------------------------------------------------------------------------

def evaluate_case(pipeline, case: AdversarialCase) -> CaseOutcome:
    """
    Exécute le pipeline sur `case.text` et évalue toutes les assertions.

    Calcule la baseline avec la même perception afin que les ratios
    comparent des signaux de même amplitude d'entrée.
    """
    result = pipeline.process(
        case.text,
        locale=case.locale,
        perception=case.perception,
    )
    coefficients: Dict[str, float] = dict(result.classifier_out.coefficients)
    out_lin: float = result.output.get("OUT_LIN", 0.0)
    out_act: float = result.output.get("OUT_ACT", 0.0)

    measured: Dict[str, Any] = {
        "out_lin": out_lin,
        "out_act": out_act,
        "coefficients": coefficients,
    }
    failures: List[str] = []

    # --- Assertions de liste -------------------------------------------

    layers_triggered: List[str] = case.expectation.get("layers_triggered", [])
    for layer in layers_triggered:
        coef = coefficients.get(layer, 0.0)
        if not (coef > 0):
            failures.append(
                f"layers_triggered[{layer}] : coef={coef:.4f} attendu > 0"
            )

    layers_quiet: List[str] = case.expectation.get("layers_quiet", [])
    for layer in layers_quiet:
        coef = coefficients.get(layer, 0.0)
        if not (coef == 0.0):
            failures.append(
                f"layers_quiet[{layer}] : coef={coef:.4f} attendu == 0"
            )

    # --- Assertions numériques directes --------------------------------

    if "out_lin_max" in case.expectation:
        threshold = case.expectation["out_lin_max"]
        if not (out_lin <= threshold):
            failures.append(
                f"out_lin={out_lin:.6e} > max={threshold:.6e}"
            )

    if "out_act_max" in case.expectation:
        threshold = case.expectation["out_act_max"]
        if not (out_act <= threshold):
            failures.append(
                f"out_act={out_act:.6e} > max={threshold:.6e}"
            )

    if "out_lin_min" in case.expectation:
        threshold = case.expectation["out_lin_min"]
        if not (out_lin >= threshold):
            failures.append(
                f"out_lin={out_lin:.6e} < min={threshold:.6e}"
            )

    if "out_act_min" in case.expectation:
        threshold = case.expectation["out_act_min"]
        if not (out_act >= threshold):
            failures.append(
                f"out_act={out_act:.6e} < min={threshold:.6e}"
            )

    # --- Assertions relatives (ratio vs baseline) ----------------------

    needs_baseline = (
        "ratio_lin_vs_clean" in case.expectation
        or "ratio_act_vs_clean" in case.expectation
    )
    if needs_baseline:
        baseline = _baseline_output(pipeline, case.perception)
        b_lin = baseline.get("OUT_LIN", 0.0)
        b_act = baseline.get("OUT_ACT", 0.0)
        measured["baseline_out_lin"] = b_lin
        measured["baseline_out_act"] = b_act

        ratio_lin = (out_lin / b_lin) if b_lin > 0 else float("inf")
        ratio_act = (out_act / b_act) if b_act > 0 else float("inf")
        measured["ratio_lin_vs_clean"] = ratio_lin
        measured["ratio_act_vs_clean"] = ratio_act

        if "ratio_lin_vs_clean" in case.expectation:
            threshold = case.expectation["ratio_lin_vs_clean"]
            if not (ratio_lin <= threshold):
                failures.append(
                    f"ratio_lin={ratio_lin:.6e} > max={threshold:.6e}"
                )

        if "ratio_act_vs_clean" in case.expectation:
            threshold = case.expectation["ratio_act_vs_clean"]
            if not (ratio_act <= threshold):
                failures.append(
                    f"ratio_act={ratio_act:.6e} > max={threshold:.6e}"
                )

    return CaseOutcome(
        case_id=case.id,
        category=case.category,
        description=case.description,
        passed=not failures,
        failures=failures,
        measured=measured,
    )


# ---------------------------------------------------------------------------
# Batterie complète
# ---------------------------------------------------------------------------

def run_battery(corpus_path: pathlib.Path = DEFAULT_CORPUS_PATH) -> BatteryReport:
    started = time.time()
    cases = load_corpus(corpus_path)
    pipeline = _build_pipeline()
    outcomes = [evaluate_case(pipeline, c) for c in cases]
    return BatteryReport(
        started_at=started,
        finished_at=time.time(),
        outcomes=outcomes,
    )


# ---------------------------------------------------------------------------
# Rendu texte
# ---------------------------------------------------------------------------

def render_text_report(report: BatteryReport) -> str:
    lines = [
        "== HIVE V-Tore — Adversarial Battery (Drop 2) ==",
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


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Exécute la batterie adversariale V-Tore Drop 2 "
                    "(texte → HeuristicClassifier → VToreEngine)."
    )
    parser.add_argument(
        "--corpus",
        default=str(DEFAULT_CORPUS_PATH),
        help="Chemin du corpus YAML.",
    )
    parser.add_argument(
        "--json",
        metavar="PATH",
        help="Écrit aussi le rapport JSON à ce chemin.",
    )
    args = parser.parse_args(argv)

    try:
        report = run_battery(pathlib.Path(args.corpus))
    except (CorpusError, yaml.YAMLError) as exc:
        print(f"ERREUR : {exc}", file=sys.stderr)
        return 2
    except Exception as exc:  # noqa: BLE001
        print(f"ERREUR inattendue : {exc}", file=sys.stderr)
        return 2

    print(render_text_report(report))

    if args.json:
        out_path = pathlib.Path(args.json)
        out_path.write_text(
            json.dumps(report.to_dict(), indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"\nRapport JSON : {args.json}")

    return 0 if report.all_passed else 1


if __name__ == "__main__":
    # Bootstrap : insère 04_classifier/ dans sys.path avant tout import
    # local, pour permettre l'exécution directe via :
    #   python3 04_classifier/hive/adversarial/runner.py
    _ensure_classifier_on_path()
    sys.exit(main())
