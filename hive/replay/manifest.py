"""
Manifest de release — calcul et vérification des hashes SHA-256.

Le manifest est le contrat binaire du Drop : il garantit que le bundle
qu'un tiers télécharge est bit-à-bit identique à celui qui a été audité.
Toute divergence (un seul bit) est détectable immédiatement.

Format du manifest (JSON) :
    {
      "version": "1.0",
      "drop": "drop-1-vYYYY.MM.DD",
      "generated_at": "2026-05-02T08:14:00Z",
      "algorithm": "sha256",
      "files": [
        {"path": "02_core_minimal/topology.py", "sha256": "...", "size": 12345},
        ...
      ],
      "bundle_hash": "<sha256 du JSON canonical sans le champ bundle_hash>"
    }
"""

from __future__ import annotations

import datetime
import hashlib
import json
import pathlib
from dataclasses import dataclass, field
from typing import Iterable, List, Tuple


MANIFEST_VERSION: str = "1.0"
ALGORITHM: str = "sha256"

# Zones du dépôt incluses dans le bundle de Drop. Tout ce qui est en
# dehors n'est pas distribué ni hashé. Cohérent avec scope-check de la CI.
INCLUDED_DIRS: tuple[str, ...] = (
    "01_manifesto",
    "02_core_minimal",
    "03_licensing",
    "04_classifier",
    "hive",
    "scripts",
)
INCLUDED_FILES: tuple[str, ...] = (
    "checklist_audit.md",
    "HIVE.md",
)

# Patterns à exclure (caches, fichiers générés, secrets potentiels).
EXCLUDED_DIR_PARTS: frozenset[str] = frozenset({
    "__pycache__", ".git", ".venv", "venv",
    ".mypy_cache", ".pytest_cache", "node_modules",
    "reference_traces",  # Géré séparément (signé indépendamment).
})
EXCLUDED_FILE_NAMES: frozenset[str] = frozenset({
    "manifest.json",  # Le manifest ne se contient pas lui-même.
})

# Chemins relatifs (POSIX) explicitement exclus du bundle. Ces fichiers
# sont des MÉTA-fichiers : ils décrivent ou produisent un audit du
# bundle, et ne peuvent pas s'inclure eux-mêmes sans circularité.
EXCLUDED_RELATIVE_PATHS: frozenset[str] = frozenset({
    "hive/REPORT.md",                 # Rapport d'audit auto-généré du Drop 1.
    "04_classifier/hive/REPORT.md",   # Rapport d'audit auto-généré du Drop 2.
})


@dataclass(frozen=True)
class FileEntry:
    path: str           # Relatif à la racine du dépôt, slashes Unix.
    sha256: str
    size: int


def _hash_file(path: pathlib.Path) -> tuple[str, int]:
    h = hashlib.sha256()
    size = 0
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
            size += len(chunk)
    return h.hexdigest(), size


def iter_bundle_files(root: pathlib.Path) -> Iterable[pathlib.Path]:
    """Itère sur les fichiers à inclure dans le bundle, ordre déterministe."""
    candidates: List[pathlib.Path] = []
    for dirname in INCLUDED_DIRS:
        d = root / dirname
        if not d.is_dir():
            continue
        for path in d.rglob("*"):
            if not path.is_file():
                continue
            if any(part in EXCLUDED_DIR_PARTS for part in path.parts):
                continue
            if path.name in EXCLUDED_FILE_NAMES:
                continue
            rel = str(path.relative_to(root)).replace("\\", "/")
            if rel in EXCLUDED_RELATIVE_PATHS:
                continue
            candidates.append(path)
    for fname in INCLUDED_FILES:
        f = root / fname
        if f.is_file():
            candidates.append(f)
    # Ordre stable POSIX pour reproductibilité bit-à-bit du JSON.
    return sorted(candidates, key=lambda p: str(p.relative_to(root)).replace("\\", "/"))


def build_manifest(
    root: pathlib.Path,
    *,
    drop_label: str,
    generated_at: datetime.datetime | None = None,
) -> dict:
    """Construit le dict manifest (JSON-serializable, ordre stable)."""
    if generated_at is None:
        generated_at = datetime.datetime.now(datetime.timezone.utc)

    files: List[FileEntry] = []
    for path in iter_bundle_files(root):
        digest, size = _hash_file(path)
        rel = str(path.relative_to(root)).replace("\\", "/")
        files.append(FileEntry(path=rel, sha256=digest, size=size))

    body = {
        "version": MANIFEST_VERSION,
        "drop": drop_label,
        "generated_at": generated_at.replace(microsecond=0).isoformat() + (
            "" if generated_at.tzinfo else "Z"
        ),
        "algorithm": ALGORITHM,
        "files": [
            {"path": f.path, "sha256": f.sha256, "size": f.size}
            for f in files
        ],
    }
    body["bundle_hash"] = _bundle_hash(body)
    return body


def _bundle_hash(manifest_without_bundle_hash: dict) -> str:
    """
    Hash canonique du manifest, calculé sur sa représentation JSON triée
    et sans le champ bundle_hash lui-même (récursivité interdite).
    """
    body = {k: v for k, v in manifest_without_bundle_hash.items() if k != "bundle_hash"}
    canonical = json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass
class VerificationOutcome:
    ok: bool
    bundle_hash_matches: bool
    files_missing: List[str] = field(default_factory=list)
    files_extra: List[str] = field(default_factory=list)
    files_mismatched: List[Tuple[str, str, str]] = field(default_factory=list)
    # tuples (path, expected, actual)


def verify_manifest(root: pathlib.Path, manifest: dict) -> VerificationOutcome:
    """
    Vérifie que le bundle du dépôt correspond strictement au manifest.
    Détecte fichiers manquants, en trop, et hashes divergents.
    """
    expected_hash = _bundle_hash(manifest)
    bundle_hash_ok = expected_hash == manifest.get("bundle_hash")

    expected = {entry["path"]: entry for entry in manifest["files"]}
    observed_paths: set[str] = set()
    mismatched: List[Tuple[str, str, str]] = []
    missing: List[str] = []

    for path in iter_bundle_files(root):
        rel = str(path.relative_to(root)).replace("\\", "/")
        observed_paths.add(rel)
        if rel not in expected:
            continue  # géré plus bas comme "extra"
        actual_hash, _size = _hash_file(path)
        if actual_hash != expected[rel]["sha256"]:
            mismatched.append((rel, expected[rel]["sha256"], actual_hash))

    for expected_path in expected:
        if expected_path not in observed_paths:
            missing.append(expected_path)
    extra = sorted(observed_paths - set(expected.keys()))

    ok = bundle_hash_ok and not mismatched and not missing and not extra
    return VerificationOutcome(
        ok=ok,
        bundle_hash_matches=bundle_hash_ok,
        files_missing=sorted(missing),
        files_extra=extra,
        files_mismatched=mismatched,
    )


__all__ = [
    "ALGORITHM",
    "EXCLUDED_DIR_PARTS",
    "FileEntry",
    "INCLUDED_DIRS",
    "MANIFEST_VERSION",
    "VerificationOutcome",
    "build_manifest",
    "iter_bundle_files",
    "verify_manifest",
]
