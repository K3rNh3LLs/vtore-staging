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

Fichiers binaires (PDF, PNG, .so…) :
    - leurs métadonnées sont nettoyées via un outil externe, dans
      l'ordre de préférence `exiftool` (générique) puis `pdftk` (PDF
      uniquement, en repli) — voir `strip_binary_file()` ;
    - si aucun des deux outils n'est disponible, OU si le nettoyage
      d'un binaire donné échoue, le script refuse la release : ces
      fichiers sont fail-closed, JAMAIS distribués tels quels avec
      leurs métadonnées d'origine. `main()` retourne alors un code de
      sortie non nul.
    - le script d'audit ni le présent script ne sont jamais touchés
      (ils contiennent les patterns par construction).

Modes :
    --dry-run  (par défaut) → affiche ce qui serait modifié (les
                               binaires ne sont jamais exécutés/écrits
                               en dry-run ; seule la disponibilité des
                               outils externes est vérifiée).
    --apply               → écrit réellement les modifications et
                             exécute réellement exiftool/pdftk.

Code de sortie :
    0  → tout est propre (texte réécrit, binaires nettoyés avec succès).
    1  → au moins un binaire n'a pas pu être anonymisé (fail-closed) :
         release refusée.
"""

from __future__ import annotations

import argparse
import pathlib
import shutil
import subprocess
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
# Anonymisation des binaires (exiftool / pdftk)
# ---------------------------------------------------------------------------

def _run_exiftool(path: pathlib.Path) -> bool:
    """Tente `exiftool -all= -overwrite_original <path>`. True si succès."""
    exiftool = shutil.which("exiftool")
    if not exiftool:
        return False
    try:
        result = subprocess.run(
            [exiftool, "-q", "-q", "-all=", "-overwrite_original", str(path)],
            capture_output=True,
        )
    except OSError:
        return False
    return result.returncode == 0


def _run_pdftk(path: pathlib.Path) -> bool:
    """Repli pour les PDF quand exiftool est absent : vide le dictionnaire
    Info via `pdftk <in> update_info <empty> output <out>`. True si succès."""
    if path.suffix.lower() != ".pdf":
        return False
    pdftk = shutil.which("pdftk")
    if not pdftk:
        return False
    tmp_out = path.with_name(path.name + ".stripped.tmp")
    tmp_info = path.with_name(path.name + ".emptyinfo.tmp")
    try:
        tmp_info.write_text("", encoding="utf-8")
        result = subprocess.run(
            [pdftk, str(path), "update_info", str(tmp_info), "output", str(tmp_out)],
            capture_output=True,
        )
        if result.returncode != 0 or not tmp_out.exists():
            return False
        tmp_out.replace(path)
        return True
    except OSError:
        return False
    finally:
        tmp_info.unlink(missing_ok=True)
        tmp_out.unlink(missing_ok=True)


def _binary_tool_available(path: pathlib.Path) -> bool:
    """Dry-run uniquement : indique si un outil *capable de traiter ce
    fichier* est présent, sans rien exécuter ni écrire."""
    if shutil.which("exiftool"):
        return True
    if path.suffix.lower() == ".pdf" and shutil.which("pdftk"):
        return True
    return False


def strip_binary_file(path: pathlib.Path, *, apply: bool) -> bool:
    """Nettoie les métadonnées d'un fichier binaire.

    En mode --apply : exécute réellement exiftool (prioritaire) puis pdftk
    (repli, PDF uniquement) et renvoie True seulement en cas de succès
    avéré. En dry-run : ne modifie/exécute rien, se contente de signaler
    si un outil capable de traiter ce fichier est disponible.

    Renvoie False si aucun outil n'est disponible ou si le nettoyage a
    échoué — l'appelant DOIT alors traiter ce binaire comme non
    anonymisable et refuser la release (fail-closed), jamais le
    distribuer tel quel.
    """
    if not apply:
        return _binary_tool_available(path)
    if _run_exiftool(path):
        return True
    if _run_pdftk(path):
        return True
    return False


# ---------------------------------------------------------------------------
# Modèle de rapport
# ---------------------------------------------------------------------------

@dataclass
class StripReport:
    text_files_modified: List[pathlib.Path] = field(default_factory=list)
    binary_files_listed: List[pathlib.Path] = field(default_factory=list)
    binary_files_stripped: List[pathlib.Path] = field(default_factory=list)
    binary_files_failed: List[pathlib.Path] = field(default_factory=list)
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
            if strip_binary_file(path, apply=apply):
                report.binary_files_stripped.append(path)
            else:
                report.binary_files_failed.append(path)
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
    print(f"   binaires anonymisés     : {len(report.binary_files_stripped)}")
    print(f"   binaires NON anonymisés : {len(report.binary_files_failed)}")

    if report.text_files_modified:
        print("\n--- Fichiers texte affectés ---")
        for p in report.text_files_modified:
            print(f"  {'(modifié)' if args.apply else '(serait modifié)'} {p}")

    if report.binary_files_stripped:
        label = "(nettoyé)" if args.apply else "(exiftool/pdftk disponible — serait nettoyé)"
        print("\n--- Binaires anonymisés via exiftool/pdftk ---")
        for p in report.binary_files_stripped:
            print(f"  {label} {p}")

    if report.binary_files_failed:
        print("\n--- ÉCHEC : binaires NON anonymisables (fail-closed) ---")
        for p in report.binary_files_failed:
            print(f"  {p}  →  exiftool/pdftk absents ou échec du nettoyage. "
                  f"Installez exiftool (ou pdftk pour les PDF) et relancez.")

    if not args.apply and report.text_files_modified:
        print("\nDry-run : relancer avec --apply pour écrire les changements.")

    if report.binary_files_failed:
        print("\nÉCHEC — binaires non anonymisés détectés : release refusée "
              "(fail-closed). Ne PAS distribuer ces fichiers tels quels.")
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
