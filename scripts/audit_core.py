#!/usr/bin/env python3
"""
audit_core.py — Étanchéité du Core V-Tore (open source)
========================================================

Automatise les sections A.1, A.2 et A.4 de checklist_audit.md :

    A.1  Aucun import externe au Core (en dehors de la stdlib).
    A.2  Aucune référence aux modules Performance propriétaires.
    A.4  Invariants géométriques de ToroidalGraph respectés (sparsité, I1).

Code de sortie :
    0  → Core étanche, prêt pour Drop.
    1  → Au moins une violation détectée. Le rapport détaille tout.

Usage :
    python3 scripts/audit_core.py [--root /chemin/vtore-staging]
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys
from dataclasses import dataclass, field
from typing import Iterable, List


# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

CORE_DIRNAME = "02_core_minimal"

# Modules autorisés à figurer dans un `import` ou `from … import …` du Core.
# Tout le reste = violation A.1.
ALLOWED_INTERNAL = frozenset({"topology", "filters", "engine"})
ALLOWED_STDLIB = frozenset({
    "__future__", "abc", "collections", "dataclasses", "enum",
    "json", "math", "os", "pathlib", "sys", "typing",
})

# Noms réservés aux modules Performance (à ne JAMAIS référencer dans le Core).
FORBIDDEN_PERF_PATTERNS = (
    re.compile(r"\bvtore_perf\b", re.IGNORECASE),
    re.compile(r"\bublinx_compute\b", re.IGNORECASE),
    re.compile(r"\bvtore\.gpu\b", re.IGNORECASE),
    re.compile(r"\bvtore\.sparse\b", re.IGNORECASE),
    re.compile(r"\bproprietary\b", re.IGNORECASE),
)

# Regex d'extraction d'imports Python (gère les `from x import …` et `import x`).
IMPORT_RE = re.compile(
    r"^\s*(?:from\s+([A-Za-z_][\w\.]*)\s+import\s+|import\s+([A-Za-z_][\w\.]*))",
    re.MULTILINE,
)


# ---------------------------------------------------------------------------
# Modèle de rapport
# ---------------------------------------------------------------------------

@dataclass
class AuditFinding:
    """Une violation détectée — toujours associée à une section du checklist."""
    section: str
    file: pathlib.Path | None
    line: int | None
    message: str

    def format(self) -> str:
        location = ""
        if self.file is not None:
            location = f"{self.file}"
            if self.line is not None:
                location += f":{self.line}"
            location += " — "
        return f"[{self.section}] {location}{self.message}"


@dataclass
class AuditReport:
    findings: List[AuditFinding] = field(default_factory=list)
    files_scanned: int = 0

    @property
    def passed(self) -> bool:
        return not self.findings

    def add(self, finding: AuditFinding) -> None:
        self.findings.append(finding)


# ---------------------------------------------------------------------------
# Section A.1 — imports externes
# ---------------------------------------------------------------------------

def audit_imports(core_dir: pathlib.Path, report: AuditReport) -> None:
    """A.1 — chaque import du Core doit être interne ou stdlib whitelistée."""
    allowed = ALLOWED_INTERNAL | ALLOWED_STDLIB
    for py_file in _python_sources(core_dir):
        report.files_scanned += 1
        text = py_file.read_text(encoding="utf-8")
        for match in IMPORT_RE.finditer(text):
            module = (match.group(1) or match.group(2) or "").split(".")[0]
            if not module or module in allowed:
                continue
            line_no = text.count("\n", 0, match.start()) + 1
            report.add(AuditFinding(
                section="A.1",
                file=py_file,
                line=line_no,
                message=f"import externe non autorisé : '{module}'",
            ))


# ---------------------------------------------------------------------------
# Section A.2 — références aux modules Performance
# ---------------------------------------------------------------------------

def audit_performance_leakage(core_dir: pathlib.Path, report: AuditReport) -> None:
    """A.2 — aucun symbole Performance ne doit fuiter dans le Core."""
    for py_file in _python_sources(core_dir):
        text = py_file.read_text(encoding="utf-8")
        for pattern in FORBIDDEN_PERF_PATTERNS:
            for match in pattern.finditer(text):
                line_no = text.count("\n", 0, match.start()) + 1
                report.add(AuditFinding(
                    section="A.2",
                    file=py_file,
                    line=line_no,
                    message=f"référence interdite à la couche Performance : '{match.group(0)}'",
                ))


# ---------------------------------------------------------------------------
# Section A.4 — invariants géométriques
# ---------------------------------------------------------------------------

def audit_topology_invariants(core_dir: pathlib.Path, report: AuditReport) -> None:
    """A.4 — instancier ToroidalGraph et vérifier qu'il respecte ses invariants.

    On insère temporairement `core_dir` dans `sys.path` puis on `import_module`
    classiquement : c'est le chemin le plus robuste pour un module qui utilise
    `from __future__ import annotations` et des dataclasses frozen.
    """
    inserted = False
    if str(core_dir) not in sys.path:
        sys.path.insert(0, str(core_dir))
        inserted = True

    try:
        if "topology" in sys.modules:
            # Forcer un rechargement propre, sinon on garderait un état précédent
            # qui pourrait masquer une régression (ex. arête patchée à la main).
            del sys.modules["topology"]
        import topology as topology_module  # type: ignore[import-not-found]
    except Exception as exc:
        report.add(AuditFinding(
            section="A.4", file=core_dir / "topology.py", line=None,
            message=f"chargement de topology.py a levé : {exc!r}",
        ))
        return
    finally:
        if inserted:
            sys.path.remove(str(core_dir))

    try:
        graph = topology_module.ToroidalGraph()
    except Exception as exc:
        report.add(AuditFinding(
            section="A.4", file=core_dir / "topology.py", line=None,
            message=f"instanciation de ToroidalGraph a levé : {exc!r}",
        ))
        return

    if graph.edge_count != topology_module.ALLOWED_EDGES:
        report.add(AuditFinding(
            section="A.4", file=core_dir / "topology.py", line=None,
            message=f"sparsité violée : {graph.edge_count} arêtes "
                    f"vs {topology_module.ALLOWED_EDGES} attendues",
        ))

    forbidden = graph.successors("TRT_RAI") & graph.OUTPUT_MODULES
    if forbidden:
        report.add(AuditFinding(
            section="A.4", file=core_dir / "topology.py", line=None,
            message=f"Invariant I1 violé : TRT_RAI → {sorted(forbidden)}",
        ))


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _python_sources(core_dir: pathlib.Path) -> Iterable[pathlib.Path]:
    """Itère sur les fichiers .py du Core, en excluant le sous-répertoire tests/."""
    for path in sorted(core_dir.rglob("*.py")):
        if "tests" in path.parts:
            continue
        if "__pycache__" in path.parts:
            continue
        yield path


def _resolve_root(arg_root: str | None) -> pathlib.Path:
    if arg_root:
        return pathlib.Path(arg_root).resolve()
    # Par défaut : le parent du dossier scripts/.
    return pathlib.Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Entrée
# ---------------------------------------------------------------------------

def run(root: pathlib.Path) -> AuditReport:
    """Exécute toutes les vérifications A.* et renvoie le rapport."""
    core_dir = root / CORE_DIRNAME
    if not core_dir.is_dir():
        report = AuditReport()
        report.add(AuditFinding(
            section="A.0", file=None, line=None,
            message=f"répertoire Core introuvable : {core_dir}",
        ))
        return report

    report = AuditReport()
    audit_imports(core_dir, report)
    audit_performance_leakage(core_dir, report)
    audit_topology_invariants(core_dir, report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit d'étanchéité du Core V-Tore")
    parser.add_argument("--root", help="Racine du dépôt vtore-staging.")
    args = parser.parse_args(argv)

    root = _resolve_root(args.root)
    print(f"== Audit Core V-Tore ==")
    print(f"   racine : {root}")

    report = run(root)
    print(f"   fichiers scannés : {report.files_scanned}")
    print(f"   violations       : {len(report.findings)}")

    if report.passed:
        print("\nOK — Core étanche.")
        return 0

    print("\n--- Violations ---")
    for finding in report.findings:
        print(f"  {finding.format()}")
    print("\nÉCHEC — corriger les points ci-dessus avant le Drop.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
