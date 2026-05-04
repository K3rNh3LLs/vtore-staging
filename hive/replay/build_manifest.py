#!/usr/bin/env python3
"""
build_manifest.py — Construit le manifest SHA-256 du Drop.

Usage :
    python3 -m hive.replay.build_manifest --drop drop-1-v2026.05.20 \
        --output hive/replay/manifest.json

À exécuter avant le tag de release. Le fichier de sortie devient le
contrat binaire public.
"""

from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import sys

from .manifest import build_manifest


HIVE_DIR = pathlib.Path(__file__).resolve().parent.parent
REPO_ROOT = HIVE_DIR.parent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Construit le manifest SHA-256 du Drop V-Tore.")
    parser.add_argument("--drop", required=True,
                        help="Label de drop (ex. drop-1-v2026.05.20).")
    parser.add_argument("--root", default=str(REPO_ROOT),
                        help="Racine du dépôt (défaut : déduit).")
    parser.add_argument("--output", default=str(HIVE_DIR / "replay" / "manifest.json"),
                        help="Chemin du manifest.json à écrire.")
    parser.add_argument("--frozen-time", metavar="ISO8601",
                        help="Force la date generated_at (utile pour reproductibilité de tests).")
    args = parser.parse_args(argv)

    root = pathlib.Path(args.root).resolve()
    if not root.is_dir():
        print(f"ERREUR : racine introuvable : {root}", file=sys.stderr)
        return 2

    if args.frozen_time:
        try:
            generated_at = datetime.datetime.fromisoformat(args.frozen_time)
        except ValueError as exc:
            print(f"ERREUR : --frozen-time invalide : {exc}", file=sys.stderr)
            return 2
    else:
        generated_at = None

    manifest = build_manifest(root, drop_label=args.drop, generated_at=generated_at)

    output_path = pathlib.Path(args.output).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False, sort_keys=False),
        encoding="utf-8",
    )

    print(f"Manifest écrit : {output_path}")
    print(f"  drop          : {manifest['drop']}")
    print(f"  fichiers      : {len(manifest['files'])}")
    print(f"  bundle_hash   : {manifest['bundle_hash']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
