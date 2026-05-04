"""
Bootstrap des tests du HIVE.

Ajoute la racine du dépôt à sys.path pour que `from hive.X import Y`
fonctionne dans les tests, exactement comme depuis la CLI.
"""

from __future__ import annotations

import pathlib
import sys

_REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
