"""
Bootstrap des tests du classifieur.

Ajoute `04_classifier/` au sys.path pour que `interface`, `heuristic_classifier`
et `pipeline` soient importables tels quels — exactement comme depuis
la CLI ou depuis un consommateur externe qui aurait inséré ce répertoire
dans son path.
"""

from __future__ import annotations

import pathlib
import sys

_CLASSIFIER_ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(_CLASSIFIER_ROOT) not in sys.path:
    sys.path.insert(0, str(_CLASSIFIER_ROOT))
