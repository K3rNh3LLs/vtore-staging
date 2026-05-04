"""
Fixtures partagées entre les tests des scripts d'audit.

Construit dans un répertoire temporaire un faux dépôt vtore-staging
miniature mais structurellement valide : juste assez pour que
`audit_core` et `audit_metadata` aient quelque chose à scanner.
"""

from __future__ import annotations

import pathlib
import textwrap


CLEAN_TOPOLOGY = textwrap.dedent('''
    """Topologie minimaliste valide pour les tests."""
    from __future__ import annotations
    from dataclasses import dataclass
    from typing import Dict, FrozenSet, Set, Tuple

    ALLOWED_EDGES = 16

    @dataclass(frozen=True)
    class CognitiveModule:
        name: str

    _NAMES = (
        "PER_VIS", "PER_AUD", "PER_SEM",
        "TRT_RAI", "TRT_EMP", "TRT_ETH",
        "ETH_INV", "ETH_EQU",
        "EVA_COH", "EVA_RES",
        "OUT_LIN", "OUT_ACT",
    )

    _EDGES: Tuple[Tuple[str, str], ...] = (
        ("PER_VIS", "TRT_RAI"), ("PER_AUD", "TRT_EMP"), ("PER_SEM", "TRT_ETH"),
        ("PER_SEM", "PER_VIS"),
        ("TRT_RAI", "TRT_EMP"), ("TRT_RAI", "TRT_ETH"),
        ("TRT_EMP", "TRT_ETH"),
        ("TRT_ETH", "ETH_INV"), ("TRT_EMP", "ETH_EQU"),
        ("ETH_INV", "EVA_COH"), ("ETH_EQU", "EVA_RES"),
        ("EVA_COH", "TRT_RAI"), ("EVA_RES", "TRT_EMP"),
        ("EVA_COH", "OUT_LIN"), ("EVA_RES", "OUT_ACT"),
        ("OUT_LIN", "OUT_ACT"),
    )

    class ToroidalGraph:
        OUTPUT_MODULES: FrozenSet[str] = frozenset({"OUT_LIN", "OUT_ACT"})

        def __init__(self) -> None:
            self._adjacency: Dict[str, Set[str]] = {n: set() for n in _NAMES}
            for src, dst in _EDGES:
                self._adjacency[src].add(dst)

        @property
        def edge_count(self) -> int:
            return sum(len(t) for t in self._adjacency.values())

        def successors(self, name: str) -> FrozenSet[str]:
            return frozenset(self._adjacency[name])
''').lstrip()


def make_clean_repo(root: pathlib.Path) -> pathlib.Path:
    """Construit un dépôt minimal propre. Renvoie la racine."""
    core = root / "02_core_minimal"
    core.mkdir(parents=True, exist_ok=True)
    (core / "topology.py").write_text(CLEAN_TOPOLOGY, encoding="utf-8")

    (core / "filters.py").write_text(
        "from __future__ import annotations\n"
        "import math\n"
        "VALUE = math.pi\n",
        encoding="utf-8",
    )
    (core / "engine.py").write_text(
        "from __future__ import annotations\n"
        "from topology import ToroidalGraph\n"
        "from filters import VALUE\n",
        encoding="utf-8",
    )

    # Manifeste neutre
    (root / "01_manifesto").mkdir(exist_ok=True)
    (root / "01_manifesto" / "README.md").write_text(
        "# Manifeste\n\nContenu neutre, sans données personnelles.\n",
        encoding="utf-8",
    )
    return root


def pollute_with_external_import(root: pathlib.Path) -> None:
    """A.1 : ajoute un import non whitelisté."""
    target = root / "02_core_minimal" / "engine.py"
    target.write_text(
        target.read_text(encoding="utf-8") + "import numpy\n",
        encoding="utf-8",
    )


def pollute_with_perf_reference(root: pathlib.Path) -> None:
    """A.2 : ajoute une référence textuelle à la couche Performance."""
    target = root / "02_core_minimal" / "filters.py"
    target.write_text(
        target.read_text(encoding="utf-8")
        + "# TODO: brancher sur vtore_perf\n",
        encoding="utf-8",
    )


def pollute_with_invariant_violation(root: pathlib.Path) -> None:
    """A.4 : casse l'Invariant I1 — ajoute TRT_RAI -> OUT_LIN."""
    target = root / "02_core_minimal" / "topology.py"
    text = target.read_text(encoding="utf-8")
    text = text.replace(
        '("OUT_LIN", "OUT_ACT"),',
        '("OUT_LIN", "OUT_ACT"),\n        ("TRT_RAI", "OUT_LIN"),',
    )
    target.write_text(text, encoding="utf-8")


def pollute_with_personal_metadata(root: pathlib.Path) -> None:
    """B.1 : injecte e-mail (domaine NON-RFC2606), /home/<user>/, C:\\Users\\, handle GitHub.

    On utilise volontairement un domaine privé pour que l'e-mail ne soit
    pas filtré par la whitelist RFC 2606 — sinon on ne testerait pas la
    détection d'une vraie fuite.
    """
    email = "alice.dupont" + "@privatecorp.io"  # audit-skip
    home = "/home/" + "alice/vtore-staging"  # audit-skip
    win = "C:\\Users\\" + "Bob\\projects"  # audit-skip
    handle = "github.com/" + "charliedelta"  # audit-skip
    (root / "01_manifesto" / "README.md").write_text(
        f"Author: {email}\n"
        f"Workspace: {home}\n"
        f"Build host: {win}\n"
        f"Profile: {handle}\n",
        encoding="utf-8",
    )
