#!/usr/bin/env python3
"""
audit_metadata.py — Chasse aux métadonnées personnelles
========================================================

Automatise la section B.1 de checklist_audit.md.

Détecte dans tous les fichiers texte distribués :
    - les adresses e-mail (`*@*.*`),
    - les chemins absolus révélant un nom d'utilisateur (`/home/<x>/`,
      `C:\\Users\\<x>\\`, `/Users/<x>/`),
    - les handles de plateformes (`@github`, `slack:@…`).

Code de sortie :
    0  → aucune fuite détectée.
    1  → au moins une métadonnée personnelle trouvée.

Le script ignore :
    - les répertoires `__pycache__`, `.git`, `.venv`, `node_modules` ;
    - les fichiers binaires (détectés via heuristique sur les premiers
      octets : présence de NUL ou ratio non-imprimables élevé) ;
    - le présent script (qui contient les patterns par construction).
"""

from __future__ import annotations

import argparse
import os
import pathlib
import re
import sys
from dataclasses import dataclass, field
from typing import Iterable, List, Pattern


# ---------------------------------------------------------------------------
# Patterns de détection
# ---------------------------------------------------------------------------

EMAIL_RE: Pattern[str] = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)
HOME_PATH_RE: Pattern[str] = re.compile(
    r"(?:/home/|/Users/)([A-Za-z0-9_.-]+)/"
)
WIN_USER_PATH_RE: Pattern[str] = re.compile(
    r"C:\\Users\\([A-Za-z0-9_.-]+)\\", re.IGNORECASE
)
SOCIAL_HANDLE_RE: Pattern[str] = re.compile(
    r"\b(?:github\.com/|slack:@|twitter\.com/|x\.com/)([A-Za-z0-9_-]+)"
)

PATTERNS: tuple[tuple[str, Pattern[str]], ...] = (
    ("email", EMAIL_RE),
    ("home_path", HOME_PATH_RE),
    ("windows_user_path", WIN_USER_PATH_RE),
    ("social_handle", SOCIAL_HANDLE_RE),
)

# Nom de la variable d'environnement permettant d'ajouter, au cas par cas et
# SANS jamais l'écrire en dur dans la source, une ou plusieurs adresses
# e-mail à ignorer (liste séparée par des virgules). Historiquement une
# adresse e-mail personnelle était hardcodée ici — c'était une fuite
# potentielle dans l'outil censé les détecter. Corrigé : plus aucun e-mail
# personnel dans le code ; à défaut de variable définie, la whitelist des
# e-mails est VIDE.
WHITELIST_EMAIL_ENV_VAR = "VTORE_AUDIT_WHITELIST_EMAIL"


def _env_whitelisted_emails() -> frozenset[str]:
    raw = os.environ.get(WHITELIST_EMAIL_ENV_VAR, "")
    return frozenset(e.strip() for e in raw.split(",") if e.strip())


# Whitelist d'occurrences manifestement non personnelles (exemples,
# placeholders documentaires…). Restée volontairement minimale et NE
# contient plus aucune adresse e-mail personnelle : ces dernières doivent
# être fournies, si besoin, via VTORE_AUDIT_WHITELIST_EMAIL.
WHITELIST_LITERALS: frozenset[str] = frozenset({
    "noreply@anthropic.com",
    "C:\\Users\\<nom>\\",
    "/home/<prenom>/",
    "/home/<user>/",
}) | _env_whitelisted_emails()

# Domaines réservés à la documentation par la RFC 2606. Toute adresse
# e-mail utilisant ces domaines est considérée comme un exemple et
# n'est PAS rapportée — c'est ce qu'on veut pour des fixtures de tests
# ou de la documentation publique.
EXAMPLE_DOMAINS: tuple[str, ...] = (
    "example.com", "example.org", "example.net",
)

# Marqueurs « pragma de ligne » : si présents sur la même ligne qu'un
# match, ce match est ignoré. Utile pour les fixtures de tests qui DOIVENT
# contenir des patterns par construction.
SKIP_LINE_MARKERS: tuple[str, ...] = (
    "# audit-skip",
    "<!-- audit-skip -->",
)

# Répertoires à ignorer entièrement.
SKIP_DIRS: frozenset[str] = frozenset({
    "__pycache__", ".git", ".venv", "venv",
    "node_modules", ".mypy_cache", ".pytest_cache",
})

# Extensions binaires connues — court-circuit avant lecture.
BINARY_EXTENSIONS: frozenset[str] = frozenset({
    ".png", ".jpg", ".jpeg", ".gif", ".pdf", ".webp",
    ".so", ".dll", ".dylib", ".o", ".a",
    ".pyc", ".pyo", ".whl", ".zip", ".tar", ".gz",
})


# ---------------------------------------------------------------------------
# Modèle de rapport
# ---------------------------------------------------------------------------

@dataclass
class MetadataFinding:
    file: pathlib.Path
    line: int
    column: int
    pattern_name: str
    matched_text: str

    def format(self) -> str:
        return (f"[B.1] {self.file}:{self.line}:{self.column} — "
                f"{self.pattern_name} : {self.matched_text!r}")


@dataclass
class MetadataReport:
    findings: List[MetadataFinding] = field(default_factory=list)
    files_scanned: int = 0
    files_skipped_binary: int = 0

    @property
    def passed(self) -> bool:
        return not self.findings

    def add(self, finding: MetadataFinding) -> None:
        self.findings.append(finding)


# ---------------------------------------------------------------------------
# Détection
# ---------------------------------------------------------------------------

def _looks_binary(path: pathlib.Path, sample_size: int = 4096) -> bool:
    """Heuristique simple : présence de NUL dans les `sample_size` premiers octets."""
    if path.suffix.lower() in BINARY_EXTENSIONS:
        return True
    try:
        with path.open("rb") as fh:
            chunk = fh.read(sample_size)
    except OSError:
        return True
    if b"\x00" in chunk:
        return True
    # Si > 30 % d'octets non-imprimables → on classe binaire.
    if not chunk:
        return False
    printable = sum(1 for b in chunk if 32 <= b < 127 or b in (9, 10, 13))
    return (printable / len(chunk)) < 0.70


def _iter_text_files(root: pathlib.Path, self_path: pathlib.Path) -> Iterable[pathlib.Path]:
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.resolve() == self_path.resolve():
            # Ne jamais auditer le script d'audit lui-même : il contient les
            # patterns par construction et générerait des faux positifs.
            continue
        if _looks_binary(path):
            continue
        yield path


def _is_skip_line(line: str) -> bool:
    return any(marker in line for marker in SKIP_LINE_MARKERS)


def _is_example_email(text: str) -> bool:
    lower = text.lower()
    return any(lower.endswith("@" + d) for d in EXAMPLE_DOMAINS)


def scan_file(path: pathlib.Path, report: MetadataReport) -> None:
    try:
        text = path.read_text(encoding="utf-8", errors="strict")
    except UnicodeDecodeError:
        report.files_skipped_binary += 1
        return

    for line_no, line in enumerate(text.splitlines(), start=1):
        if _is_skip_line(line):
            continue
        for name, pattern in PATTERNS:
            for match in pattern.finditer(line):
                matched = match.group(0)
                if matched in WHITELIST_LITERALS:
                    continue
                if name == "email" and _is_example_email(matched):
                    continue
                report.add(MetadataFinding(
                    file=path,
                    line=line_no,
                    column=match.start() + 1,
                    pattern_name=name,
                    matched_text=matched,
                ))


def run(root: pathlib.Path) -> MetadataReport:
    report = MetadataReport()
    self_path = pathlib.Path(__file__)
    for path in _iter_text_files(root, self_path):
        report.files_scanned += 1
        scan_file(path, report)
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
        description="Audit des métadonnées personnelles dans le dépôt V-Tore"
    )
    parser.add_argument("--root", help="Racine du dépôt vtore-staging.")
    args = parser.parse_args(argv)

    root = _resolve_root(args.root)
    print("== Audit métadonnées V-Tore ==")
    print(f"   racine : {root}")

    report = run(root)
    print(f"   fichiers scannés         : {report.files_scanned}")
    print(f"   binaires/illisibles ignorés : {report.files_skipped_binary}")
    print(f"   fuites détectées         : {len(report.findings)}")

    if report.passed:
        print("\nOK — aucune métadonnée personnelle.")
        return 0

    print("\n--- Fuites ---")
    for finding in report.findings:
        print(f"  {finding.format()}")
    print("\nÉCHEC — anonymiser les fichiers avant le Drop.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
