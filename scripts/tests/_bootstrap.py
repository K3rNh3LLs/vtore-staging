"""
Bootstrap des tests des scripts d'audit.

Insère `scripts/` dans sys.path pour que `audit_core`, `audit_metadata`
et `strip_metadata` soient importables tels quels — exactement comme
quand on les exécute en CLI.
"""

from __future__ import annotations

import pathlib
import sys

_SCRIPTS_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))
