#!/usr/bin/env python3
"""
strip_metadata.py — Anonymisation des fichiers texte
=====================================================

Réécrit en place les fichiers texte du dépôt pour neutraliser les
métadonnées personnelles détectées par `audit_metadata.py` :

    - les adresses e-mail sont remplacées par `<redacted-email>` ;
    - les chemins `/home/<user>/` et `C:\\Users\\<user>\\` sont
      réécrits avec `<redacted-user>` à la place du nom d'utilisateur ;
    - les handles sociaux sont remplacés par `<redacted-handle>`.

Le script ne touche **jamais** :
    - les fichiers binaires (PDF, PNG, .so…) — ils nécessitent un
      traitement externe (`exiftool`, `pdftk`, etc.) qui sera intégré
      dans un Drop ultérieur. Ces fichiers sont **listés** en sortie.
    - le script d'audit ni le présent script (qui contiennent les
      patterns par construction).

Modes :
    --dry-run  (par défaut) → affiche ce qui serait modifié.
    --apply               → écrit réellement les modifications.

Code de sortie : toujours 0, sauf erreur d'I/O.
"""

from __future__ import annotations

import argparse
import pathlib
import sys
from dataclasses import dataclass, field
from typing import Callable, List, Pattern, Tuple

# On réutilise la détection d'audit_metadata pour rester cohérent.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from audit_metadata import (  # noqa: E402
    BINARY_EXTENSIONS,
    EMAIL_RE,
    HOME_PATH_RE,
    SKIP_DIRS,
    SOCIAL_HANDLE_RE,
    WHITELIST_LITERALS,
    WIN_USER_PATH_RE,
    _looks_binary,
)


# ---------------------------------------------------------------------------
# Règles de réécriture
# ---------------------------------------------------------------------------

def _replace_email(match) -> str:
    if match.group(0) in WHITELIST_LITERALS:
        return match.group(0)
    return "<redacted-email>"


def _replace_home(match) -> str:
    full = match.group(0)
    if full in WHITELIST_LITERALS:
        return full
    # Conserve le préfixe (/home/ ou /Users/) et la barre finale.
    prefix = "/home/" if full.startswith("/home/") else "/Users/"
    return f"{prefix}<redacted-user>/"


def _replace_win_user(match) -> str:
    full = match.group(0)
    if full in WHITELIST_LITERALS:
        return full
    return r"C:\Users\<redacted-user>\\"


def _replace_handle(match) -> str:
    # On préserve le préfixe `github.com/` etc., on ne masque que le handle.
    full = match.group(0)
    handle = match.group(1)
    return full[: -len(handle)] + "<redacted-handle>"


REPLACERS: tuple[tuple[Pattern[str], Callable[[object], str]], ...] = (
    (EMAIL_RE, _replace_email),
    (HOME_PATH_RE, _replace_home),
    (WIN_USER_PATH_RE, _replace_win_user),
    (SOCIAL_HANDLE_RE, _replace_handle),
)


# ---------------------------------------------------------------------------
# Modèle de rapport
# ---------------------------------------------------------------------------

@dataclass
class StripReport:
    text_files_modified: List[pathlib.Path] = field(default_factory=list)
    binary_files_listed: List[pathlib.Path] = field(default_factory=list)
    files_unchanged: int = 0


# ---------------------------------------------------------------------------
# Cœur
# ---------------------------------------------------------------------------

def _self_paths() -> set[pathlib.Path]:
    here = pathlib.Path(__file__).resolve()
    return {here, here.parent / "audit_metadata.py"}


def _strip_text(text: str) -> Tuple[str, int]:
    """Applique tous les replacers, renvoie (texte_modifié, nb_substitutions)."""
    total = 0
    for pattern, repl in REPLACERS:
        text, n = pattern.subn(repl, text)
        total += n
    return text, total


def process_file(path: pathlib.Path, *, apply: bool, report: StripReport) -> None:
    try:
        original = path.read_text(encoding="utf-8")
    except (UnicodeDecodeError, OSError):
        report.binary_files_listed.append(path)
        return

    new_text, n = _strip_text(original)
    if n == 0:
        report.files_unchanged += 1
        return

    report.text_files_modified.append(path)
    if apply:
        path.write_text(new_text, encoding="utf-8")


def run(root: pathlib.Path, *, apply: bool) -> StripReport:
    report = StripReport()
    self_paths = _self_paths()

    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.resolve() in self_paths:
            continue
        if path.suffix.lower() in BINARY_EXTENSIONS or _looks_binary(path):
            report.binary_files_listed.append(path)
            continue
        process_file(path, apply=apply, report=report)

    return report


# ---------------------------------------------------------------------------
# Entrée
# ---------------------------------------------------------------------------

def _resolve_root(arg_root: str | None) -> pathlib.Path:
    if arg_root:
        return pathlib.Path(arg_root).resolve()
    return pathlib.Path(__file__).resolve().parent.parent


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Anonymise les fichiers texte du dépôt V-Tore."
    )
    parser.add_argument("--root", help="Racine du dépôt vtore-staging.")
    parser.add_argument(
        "--apply", action="store_true",
        help="Applique réellement les modifications. Sans ce flag : dry-run.",
    )
    args = parser.parse_args(argv)

    root = _resolve_root(args.root)
    mode = "APPLY" if args.apply else "DRY-RUN"

    print(f"== strip_metadata V-Tore ({mode}) ==")
    print(f"   racine : {root}")

    report = run(root, apply=args.apply)
    print(f"   fichiers texte modifiés : {len(report.text_files_modified)}")
    print(f"   fichiers inchangés      : {report.files_unchanged}")
    print(f"   binaires listés         : {len(report.binary_files_listed)}")

    if report.text_files_modified:
        print("\n--- Fichiers texte affectés ---")
        for p in report.text_files_modified:
            print(f"  {'(modifié)' if args.apply else '(serait modifié)'} {p}")

    if report.binary_files_listed:
        print("\n--- Binaires nécessitant un traitement externe ---")
        for p in report.binary_files_listed:
            print(f"  {p}  →  utilisez exiftool, pdftk, etc.")

    if not args.apply and report.text_files_modified:
        print("\nDry-run : relancer avec --apply pour écrire les changements.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
