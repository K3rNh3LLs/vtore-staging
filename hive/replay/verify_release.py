#!/usr/bin/env python3
"""
verify_release.py — Vérifie qu'un dépôt cloné correspond au manifest.

Usage type pour un tiers qui veut vérifier le Drop :

    git clone … vtore-staging
    cd vtore-staging
    git checkout drop-1-vYYYY.MM.DD
    python3 -m hive.replay.verify_release

Code de sortie :
    0 → bundle conforme au manifest (bit-à-bit).
    1 → divergence détectée (fichier manquant, en trop, ou hash différent).
    2 → erreur de chargement.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

from .manifest import verify_manifest


HIVE_DIR = pathlib.Path(__file__).resolve().parent.parent
REPO_ROOT = HIVE_DIR.parent
DEFAULT_MANIFEST = HIVE_DIR / "replay" / "manifest.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Vérifie le bundle V-Tore contre son manifest SHA-256."
    )
    parser.add_argument("--root", default=str(REPO_ROOT),
                        help="Racine du dépôt à vérifier.")
    parser.add_argument("--manifest", default=str(DEFAULT_MANIFEST),
                        help="Chemin du manifest.json publié.")
    args = parser.parse_args(argv)

    manifest_path = pathlib.Path(args.manifest)
    if not manifest_path.is_file():
        print(f"ERREUR : manifest introuvable : {manifest_path}", file=sys.stderr)
        return 2

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        print(f"ERREUR : manifest invalide : {exc}", file=sys.stderr)
        return 2

    root = pathlib.Path(args.root).resolve()
    outcome = verify_manifest(root, manifest)

    print("== HIVE V-Tore — Vérification de release ==")
    print(f"   manifest      : {manifest_path}")
    print(f"   drop          : {manifest.get('drop', '?')}")
    print(f"   bundle_hash   : {manifest.get('bundle_hash', '?')[:16]}…")
    print(f"   fichiers      : {len(manifest['files'])}")
    print()

    if outcome.ok:
        print("OK — bundle conforme au manifest, bit-à-bit.")
        return 0

    if not outcome.bundle_hash_matches:
        print("ÉCHEC : bundle_hash recalculé ≠ bundle_hash publié.")
    if outcome.files_missing:
        print(f"\nFichiers MANQUANTS ({len(outcome.files_missing)}) :")
        for p in outcome.files_missing:
            print(f"  - {p}")
    if outcome.files_extra:
        print(f"\nFichiers EN TROP ({len(outcome.files_extra)}) :")
        for p in outcome.files_extra:
            print(f"  + {p}")
    if outcome.files_mismatched:
        print(f"\nFichiers MODIFIÉS ({len(outcome.files_mismatched)}) :")
        for path, expected, actual in outcome.files_mismatched:
            print(f"  ! {path}")
            print(f"      attendu : {expected}")
            print(f"      observé : {actual}")

    print("\nÉCHEC — bundle non conforme.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
