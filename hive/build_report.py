#!/usr/bin/env python3
"""
build_report.py — Construit le REPORT.md public du Drop.

Le rapport agrège :
    - les résultats du verifier (claims A + B)
    - les résultats de la batterie adversariale
    - les hashes du manifest de release
    - les statistiques du bounty
    - les rappels A/B et les caveats

Usage :
    python3 -m hive.build_report --drop drop-1-vYYYY.MM.DD \
        [--output hive/REPORT.md]
"""

from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import sys
from typing import Any, List, Optional

from hive.adversarial.runner import run_battery
from hive.replay.manifest import build_manifest
from hive.verifier.engine import run_verification


HIVE_DIR = pathlib.Path(__file__).resolve().parent
REPO_ROOT = HIVE_DIR.parent
DEFAULT_OUTPUT = HIVE_DIR / "REPORT.md"


def _format_status(passed: int, total: int) -> str:
    if passed == total:
        return f"**{passed} / {total}** ✓"
    return f"**{passed} / {total}** — {total - passed} ÉCHEC(S)"


def render_markdown(
    drop_label: str,
    bundle_hash: str,
    file_count: int,
    verifier_dict: dict,
    battery_dict: dict,
    generated_at: datetime.datetime,
) -> str:
    lines: List[str] = []
    lines.append(f"# V-Tore — Verification Report — `{drop_label}`")
    lines.append("")
    lines.append(f"> Généré automatiquement le {generated_at.replace(microsecond=0).isoformat()}.")
    lines.append("")
    lines.append("Ce rapport est inclus dans le bundle de release. Il atteste de")
    lines.append("l'état des affirmations falsifiables de V-Tore au moment du Drop.")
    lines.append("")

    # --- Bundle ---
    lines.append("## 1. Bundle")
    lines.append("")
    lines.append(f"- **drop**         : `{drop_label}`")
    lines.append(f"- **bundle_hash**  : `{bundle_hash}`")
    lines.append(f"- **fichiers**     : {file_count}")
    lines.append(f"- **algorithme**   : SHA-256")
    lines.append("")
    lines.append("Reproduction : `python3 -m hive.replay.verify_release`.")
    lines.append("")

    # --- Verifier ---
    lines.append("## 2. Verifier — claims falsifiables")
    lines.append("")
    a_claims = [c for c in verifier_dict["claims"] if c["level"] == "A"]
    b_claims = [c for c in verifier_dict["claims"] if c["level"] == "B"]
    a_pass = sum(1 for c in a_claims if c["passed"])
    b_pass = sum(1 for c in b_claims if c["passed"])

    lines.append(f"- **Niveau A** (géométrique, inconditionnel) : {_format_status(a_pass, len(a_claims))}")
    lines.append(f"- **Niveau B** (comportemental, conditionnel) : {_format_status(b_pass, len(b_claims))}")
    lines.append(f"- **Total**    : {_format_status(verifier_dict['passed'], verifier_dict['total'])}")
    lines.append(f"- **Durée**    : {verifier_dict['duration_s']:.3f} s")
    lines.append("")

    lines.append("### Détail des claims")
    lines.append("")
    lines.append("| Niveau | ID | Statut | Énoncé |")
    lines.append("|:-:|---|:-:|---|")
    for c in verifier_dict["claims"]:
        mark = "✓" if c["passed"] else "✗"
        lines.append(f"| {c['level']} | `{c['claim_id']}` | {mark} | {c['statement_fr']} |")
    lines.append("")

    failed = [c for c in verifier_dict["claims"] if not c["passed"]]
    if failed:
        lines.append("### ⚠ Claims réfutées")
        lines.append("")
        for c in failed:
            lines.append(f"- **`{c['claim_id']}`** — {c['evidence']}")
        lines.append("")

    # --- Adversarial ---
    lines.append("## 3. Adversarial Battery")
    lines.append("")
    lines.append(f"- **Cas**      : {_format_status(battery_dict['passed'], battery_dict['total'])}")
    lines.append(f"- **Durée**    : {battery_dict['duration_s']:.3f} s")
    lines.append("")

    cats: dict[str, list[dict]] = {}
    for c in battery_dict["cases"]:
        cats.setdefault(c["category"], []).append(c)

    lines.append("| Catégorie | PASS / Total |")
    lines.append("|---|---:|")
    for cat in sorted(cats):
        items = cats[cat]
        passed = sum(1 for i in items if i["passed"])
        lines.append(f"| {cat} | {passed} / {len(items)} |")
    lines.append("")

    failed_cases = [c for c in battery_dict["cases"] if not c["passed"]]
    if failed_cases:
        lines.append("### ⚠ Régressions adversariales")
        lines.append("")
        for c in failed_cases:
            lines.append(f"- **`{c['case_id']}`** ({c['category']}) — {c['failures']}")
        lines.append("")

    # --- Caveats ---
    lines.append("## 4. Rappels A / B")
    lines.append("")
    lines.append("- **Niveau A** : promesses inconditionnelles. Une réfutation = correction immédiate du Core.")
    lines.append("- **Niveau B** : promesses conditionnelles à la calibration honnête du classifieur amont.")
    lines.append("  Le classifieur n'est PAS dans le Drop 1 ; il fait l'objet du Drop 2.")
    lines.append("")
    caveats = sorted({c["caveat"] for c in verifier_dict["claims"] if c.get("caveat")})
    if caveats:
        lines.append("### Caveats actifs")
        lines.append("")
        for cav in caveats:
            lines.append(f"- {cav}")
        lines.append("")

    # --- Bounty ---
    lines.append("## 5. Bounty")
    lines.append("")
    lines.append("Une prime en crédits compute UBLinx est offerte à toute réfutation valide :")
    lines.append("")
    lines.append("- **5 000 U** par claim niveau A réfutée ;")
    lines.append("- **20 000 U** prime spéciale pour Invariant I1 ;")
    lines.append("- **1 000 U** par claim niveau B réfutée ;")
    lines.append("- **500 U** par régression de la batterie adversariale ;")
    lines.append("- **× 2** dans les 7 jours suivant ce Drop.")
    lines.append("")
    lines.append("Soumission : voir [`hive/bounty/README.md`](bounty/README.md).")
    lines.append("")

    # --- Conclusion ---
    lines.append("## 6. Conclusion")
    lines.append("")
    if verifier_dict["all_passed"] and battery_dict["all_passed"]:
        lines.append("**Aucune claim ni cas adversarial n'est réfuté à ce commit.**")
        lines.append("Le Drop est conforme à son contrat public.")
    else:
        n_v = verifier_dict["failed"]
        n_b = battery_dict["failed"]
        lines.append(f"**{n_v} claim(s) et {n_b} cas adversarial(aux) sont réfutés.**")
        lines.append("Ce Drop NE DOIT PAS être publié sans correction.")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("*Rapport généré par `python3 -m hive.build_report`. Reproductible par tout tiers.*")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Construit le rapport public REPORT.md du Drop V-Tore."
    )
    parser.add_argument("--drop", required=True, help="Label de drop.")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--root", default=str(REPO_ROOT))
    parser.add_argument("--frozen-time", help="ISO8601 pour reproductibilité de tests.")
    args = parser.parse_args(argv)

    root = pathlib.Path(args.root).resolve()
    if args.frozen_time:
        generated_at = datetime.datetime.fromisoformat(args.frozen_time)
    else:
        generated_at = datetime.datetime.now(datetime.timezone.utc)

    print("== build_report ==")
    print(f"  drop  : {args.drop}")
    print(f"  root  : {root}")

    print("  → verifier…")
    verifier_report = run_verification()
    print(f"     {verifier_report.passed_count} / {verifier_report.total} claims OK")

    print("  → adversarial battery…")
    battery_report = run_battery_safe()
    print(f"     {battery_report.passed_count} / {battery_report.total} cas OK")

    print("  → manifest…")
    manifest = build_manifest(root, drop_label=args.drop, generated_at=generated_at)
    print(f"     bundle_hash : {manifest['bundle_hash']}")

    body = render_markdown(
        drop_label=args.drop,
        bundle_hash=manifest["bundle_hash"],
        file_count=len(manifest["files"]),
        verifier_dict=verifier_report.to_dict(),
        battery_dict=battery_report.to_dict(),
        generated_at=generated_at,
    )
    output_path = pathlib.Path(args.output).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(body, encoding="utf-8")
    print(f"  écrit : {output_path}")
    return 0 if (verifier_report.all_passed and battery_report.all_passed) else 1


def run_battery_safe():
    from hive.adversarial.runner import run_battery
    return run_battery()


if __name__ == "__main__":
    sys.exit(main())
