#!/usr/bin/env python3
"""
make_release.py — Construit en une commande le bundle de release V-Tore.

Pipeline complet du Drop 1 + Drop 2 :

    1. Vérifie que le dépôt est propre (audit_core, audit_metadata).
    2. Lance toutes les suites de tests (Core, scripts, hive).
    3. Exécute le HIVE verifier Drop 1 (20 claims) et la batterie adversariale Drop 1 (20 cas).
    4. Lance les tests Classifier Drop 2 (170 tests : interface, heuristic, pipeline, HIVE).
    5. Exécute le HIVE verifier Drop 2 (22 claims) et la batterie adversariale Drop 2 (20 cas).
    6. Construit le manifest SHA-256.
    7. Génère le REPORT.md public.
    8. Vérifie que le manifest se valide lui-même (sanité bit-à-bit).
    9. Affiche les commandes git tag à exécuter manuellement.

Code de sortie :
    0 → release autorisée. Les artefacts sont prêts à committer.
    n>0 → bitmask des étages en échec.

Usage :
    python3 scripts/make_release.py --drop drop-2-v2026.05.20

L'utilisateur est responsable de :
    - committer les artefacts générés (REPORT.md + manifest.json) ;
    - créer et signer le tag Git.
"""

from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import subprocess
import sys
from dataclasses import dataclass, field
from typing import List


REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
HIVE_DIR = REPO_ROOT / "hive"
CORE_DIR = REPO_ROOT / "02_core_minimal"
SCRIPTS_DIR = REPO_ROOT / "scripts"
CLASSIFIER_DIR = REPO_ROOT / "04_classifier"
CLASSIFIER_HIVE_DIR = REPO_ROOT / "04_classifier" / "hive"

REPORT_PATH = HIVE_DIR / "REPORT.md"
MANIFEST_PATH = HIVE_DIR / "replay" / "manifest.json"


@dataclass
class Step:
    name: str
    bit: int
    cmd: List[str]
    cwd: pathlib.Path = REPO_ROOT
    optional: bool = False


@dataclass
class StepOutcome:
    step: Step
    exit_code: int
    output: str = ""

    @property
    def passed(self) -> bool:
        return self.exit_code == 0


def _run(step: Step) -> StepOutcome:
    completed = subprocess.run(
        step.cmd,
        cwd=str(step.cwd),
        capture_output=True,
        text=True,
    )
    output = completed.stdout
    if completed.stderr:
        output += "\n[stderr]\n" + completed.stderr
    return StepOutcome(step=step, exit_code=completed.returncode, output=output)


def build_pipeline(drop_label: str, frozen_time: str | None) -> List[Step]:
    py = sys.executable
    common_build_args = ["--drop", drop_label]
    if frozen_time:
        common_build_args += ["--frozen-time", frozen_time]

    steps = [
        Step("audit_core", 1, [py, str(SCRIPTS_DIR / "audit_core.py"), "--root", str(REPO_ROOT)]),
        Step("audit_metadata", 2, [py, str(SCRIPTS_DIR / "audit_metadata.py"), "--root", str(REPO_ROOT)]),
        Step("tests_core", 4, [py, "-m", "unittest", "discover", "-s", "tests", "-t", "."],
             cwd=CORE_DIR),
        Step("tests_scripts", 8, [py, "-m", "unittest", "discover", "-s", "tests", "-t", "."],
             cwd=SCRIPTS_DIR),
        Step("tests_hive", 16, [py, "-m", "unittest", "discover", "-s", "hive/tests", "-t", "."]),
        Step("hive_verifier", 32, [py, "-m", "hive.verifier.engine"]),
        Step("hive_adversarial", 64, [py, "-m", "hive.adversarial.runner"]),
        Step("tests_classifier", 128,
             [py, "-m", "unittest", "discover", "-s", "04_classifier"],
             cwd=REPO_ROOT),
        Step("hive_verifier_drop2", 256,
             [py, str(CLASSIFIER_HIVE_DIR / "run_verifier.py")]),
        Step("hive_adversarial_drop2", 512,
             [py, str(CLASSIFIER_HIVE_DIR / "run_adversarial.py")]),
        Step("build_manifest", 1024,
             [py, "-m", "hive.replay.build_manifest",
              "--output", str(MANIFEST_PATH), *common_build_args]),
        Step("build_report", 2048,
             [py, "-m", "hive.build_report",
              "--output", str(REPORT_PATH), *common_build_args]),
        Step("verify_release", 4096,
             [py, "-m", "hive.replay.verify_release", "--manifest", str(MANIFEST_PATH)]),
    ]
    return steps


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Construit un Drop V-Tore en une commande.")
    parser.add_argument("--drop", required=True,
                        help="Label de drop (ex. drop-1-v2026.05.20).")
    parser.add_argument("--frozen-time", metavar="ISO8601",
                        help="Force le timestamp pour reproductibilité de tests.")
    parser.add_argument("--quiet", action="store_true",
                        help="N'affiche le détail que pour les étages échoués.")
    args = parser.parse_args(argv)

    if not args.drop.startswith("drop-"):
        print(f"WARN : le label '{args.drop}' ne commence pas par 'drop-' — convention conseillée.")

    print(f"== make_release V-Tore — {args.drop} ==")
    print(f"   racine : {REPO_ROOT}\n")

    pipeline = build_pipeline(args.drop, args.frozen_time)
    bitmask = 0
    outcomes: List[StepOutcome] = []

    for step in pipeline:
        sys.stdout.write(f"  [..] {step.name} ... ")
        sys.stdout.flush()
        outcome = _run(step)
        outcomes.append(outcome)
        marker = "OK  " if outcome.passed else "FAIL"
        print(f"\r  [{marker}] {step.name}     ")
        if not outcome.passed:
            bitmask |= step.bit
        if (not outcome.passed) or (not args.quiet):
            for line in outcome.output.splitlines()[:6]:
                print(f"        │ {line}")
            if len(outcome.output.splitlines()) > 6:
                print(f"        │ … ({len(outcome.output.splitlines())} lignes)")

    print()
    if bitmask == 0:
        # Récupère le bundle_hash du manifest pour info.
        try:
            manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
            bh = manifest.get("bundle_hash", "?")
        except Exception:
            bh = "?"

        print("== RELEASE AUTORISÉE ==")
        print(f"   drop          : {args.drop}")
        print(f"   bundle_hash   : {bh}")
        print(f"   manifest      : {MANIFEST_PATH.relative_to(REPO_ROOT)}")
        print(f"   report        : {REPORT_PATH.relative_to(REPO_ROOT)}")
        print()
        print("Étapes manuelles restantes :")
        print(f"  git add {MANIFEST_PATH.relative_to(REPO_ROOT)} \\")
        print(f"          {REPORT_PATH.relative_to(REPO_ROOT)}")
        print(f"  git commit -m 'Release artifacts for {args.drop}'")
        print(f"  git tag -s {args.drop} -m 'V-Tore Engine {args.drop}'")
        print(f"  git push origin {args.drop}")
        return 0

    print(f"== ÉCHEC DE RELEASE (bitmask={bitmask}) ==")
    failed = [o.step.name for o in outcomes if not o.passed]
    print(f"   étages échoués : {failed}")
    print("   → corriger avant de retenter.")
    return bitmask


if __name__ == "__main__":
    sys.exit(main())
