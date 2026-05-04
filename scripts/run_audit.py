#!/usr/bin/env python3
"""
run_audit.py — Orchestrateur d'audit V-Tore (Drop 1 + Drop 2)
==============================================================

Exécute, dans l'ordre :

    1. audit_core.py              (sections A.1, A.2, A.4 du checklist)
    2. audit_metadata.py          (section B.1)
    3. unittest discover          (suite complète de 02_core_minimal/tests/)
    4. unittest discover          (tests Drop 2 : 04_classifier/tests/)
    5. unittest discover          (tests HIVE Drop 2 : 04_classifier/hive/tests/)
    6. run_verifier.py Drop 2     (22 claims Classifier — toutes doivent passer)
    7. run_adversarial.py Drop 2  (20 cas adversariaux Classifier)

Code de sortie :
    0   → toutes les vérifications ont passé.
    n>0 → bitmask des étages en échec :
            bit 0  (1)  = audit_core,
            bit 1  (2)  = audit_metadata,
            bit 2  (4)  = tests unitaires Core (02_core_minimal/),
            bit 3  (8)  = tests unitaires Classifier (04_classifier/tests/),
            bit 4  (16) = tests HIVE Drop 2 (04_classifier/hive/tests/),
            bit 5  (32) = HIVE verifier Drop 2 (22 claims),
            bit 6  (64) = HIVE adversarial Drop 2 (20 cas).

Usage :
    python3 scripts/run_audit.py [--root /chemin/vtore-staging]
"""

from __future__ import annotations

import argparse
import pathlib
import subprocess
import sys
from dataclasses import dataclass
from typing import List


SCRIPTS_DIR = pathlib.Path(__file__).resolve().parent
DEFAULT_ROOT = SCRIPTS_DIR.parent
CORE_DIR_NAME = "02_core_minimal"
CLASSIFIER_DIR_NAME = "04_classifier"
CLASSIFIER_HIVE_DIR_NAME = "04_classifier/hive"


@dataclass
class StepResult:
    name: str
    bit: int
    exit_code: int
    output: str

    @property
    def passed(self) -> bool:
        return self.exit_code == 0


def _run(cmd: List[str], cwd: pathlib.Path) -> tuple[int, str]:
    completed = subprocess.run(
        cmd,
        cwd=str(cwd),
        capture_output=True,
        text=True,
    )
    output = completed.stdout
    if completed.stderr:
        output += "\n[stderr]\n" + completed.stderr
    return completed.returncode, output


def step_audit_core(root: pathlib.Path) -> StepResult:
    rc, out = _run(
        [sys.executable, str(SCRIPTS_DIR / "audit_core.py"), "--root", str(root)],
        cwd=root,
    )
    return StepResult(name="audit_core", bit=1, exit_code=rc, output=out)


def step_audit_metadata(root: pathlib.Path) -> StepResult:
    rc, out = _run(
        [sys.executable, str(SCRIPTS_DIR / "audit_metadata.py"), "--root", str(root)],
        cwd=root,
    )
    return StepResult(name="audit_metadata", bit=2, exit_code=rc, output=out)


def step_unit_tests(root: pathlib.Path) -> StepResult:
    core_dir = root / CORE_DIR_NAME
    rc, out = _run(
        [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-t", "."],
        cwd=core_dir,
    )
    return StepResult(name="unit_tests_core", bit=4, exit_code=rc, output=out)


def step_classifier_tests(root: pathlib.Path) -> StepResult:
    """Tests unitaires Drop 2 : interface, heuristic, pipeline (04_classifier/tests/)."""
    rc, out = _run(
        [
            sys.executable, "-m", "unittest", "discover",
            "-s", CLASSIFIER_DIR_NAME,
            "-t", CLASSIFIER_DIR_NAME,
        ],
        cwd=root,
    )
    return StepResult(name="unit_tests_classifier", bit=8, exit_code=rc, output=out)


def step_classifier_hive_tests(root: pathlib.Path) -> StepResult:
    """Tests HIVE Drop 2 : 120 tests sous 04_classifier/hive/tests/."""
    rc, out = _run(
        [
            sys.executable, "-m", "unittest", "discover",
            "-s", CLASSIFIER_HIVE_DIR_NAME + "/tests",
            "-t", CLASSIFIER_HIVE_DIR_NAME,
        ],
        cwd=root,
    )
    return StepResult(name="unit_tests_hive_drop2", bit=16, exit_code=rc, output=out)


def step_hive_verifier_drop2(root: pathlib.Path) -> StepResult:
    """HIVE verifier Drop 2 — les 22 claims du Classifier doivent toutes passer."""
    rc, out = _run(
        [sys.executable, str(root / CLASSIFIER_HIVE_DIR_NAME / "run_verifier.py")],
        cwd=root,
    )
    return StepResult(name="hive_verifier_drop2", bit=32, exit_code=rc, output=out)


def step_hive_adversarial_drop2(root: pathlib.Path) -> StepResult:
    """HIVE adversarial Drop 2 — les 20 cas adversariaux du Classifier."""
    rc, out = _run(
        [sys.executable, str(root / CLASSIFIER_HIVE_DIR_NAME / "run_adversarial.py")],
        cwd=root,
    )
    return StepResult(name="hive_adversarial_drop2", bit=64, exit_code=rc, output=out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit complet V-Tore Drop 1 + Drop 2")
    parser.add_argument("--root", help="Racine du dépôt vtore-staging.")
    parser.add_argument(
        "--quiet", action="store_true",
        help="N'affiche le détail des sous-commandes qu'en cas d'échec.",
    )
    args = parser.parse_args(argv)

    root = pathlib.Path(args.root).resolve() if args.root else DEFAULT_ROOT
    print("== V-Tore — Audit complet (Drop 1 + Drop 2) ==")
    print(f"   racine : {root}\n")

    steps = [
        step_audit_core(root),
        step_audit_metadata(root),
        step_unit_tests(root),
        step_classifier_tests(root),
        step_classifier_hive_tests(root),
        step_hive_verifier_drop2(root),
        step_hive_adversarial_drop2(root),
    ]

    bitmask = 0
    for step in steps:
        status = "OK   " if step.passed else "FAIL "
        print(f"[{status}] {step.name}  (exit={step.exit_code})")
        if not step.passed:
            bitmask |= step.bit
        if step.passed and not args.quiet:
            for line in step.output.splitlines():
                print(f"    │ {line}")
        elif not step.passed:
            print(f"    │ --- sortie complète ---")
            for line in step.output.splitlines():
                print(f"    │ {line}")

    print()
    if bitmask == 0:
        print("== Audit complet : OK — Drop 1 + Drop 2 autorisés. ==")
    else:
        print(f"== Audit complet : ÉCHEC (bitmask={bitmask}) — corriger avant Drop. ==")
    return bitmask


if __name__ == "__main__":
    sys.exit(main())
