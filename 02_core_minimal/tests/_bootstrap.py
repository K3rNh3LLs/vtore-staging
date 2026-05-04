"""
Bootstrap commun aux tests V-Tore.

Ajoute le répertoire `02_core_minimal/` à `sys.path` afin que les modules
`topology`, `filters` et `engine` soient importables tels quels, exactement
comme dans le code de production. Ainsi les tests reflètent la topologie
d'imports réelle du Core, sans introduire de packaging artificiel.
"""

from __future__ import annotations

import pathlib
import sys

_CORE_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(_CORE_ROOT) not in sys.path:
    sys.path.insert(0, str(_CORE_ROOT))
