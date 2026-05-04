"""
Bootstrap des tests du HIVE Drop 2.

Insère deux répertoires dans sys.path :

    1. `04_classifier/`        — pour que `pipeline`, `heuristic_classifier`,
                                  `interface` (et `hive.adversarial.runner`)
                                  soient importables.
    2. `04_classifier/hive/`   — pour que `verifier.engine`,
                                  `verifier.context`, `verifier.checks.*`
                                  soient importables top-level.

Sans installation de package, exactement comme le bootstrap de
`04_classifier/tests/_bootstrap.py` le fait pour les modules
`interface`, `heuristic_classifier` et `pipeline`. Le dossier
`04_classifier/` n'étant pas un identifiant Python valide (préfixe
numérique), on ne peut pas faire `from 04_classifier.hive.verifier...`
— d'où l'insertion explicite des deux racines.
"""

from __future__ import annotations

import pathlib
import sys

# 04_classifier/hive/tests/ → remonter de 3 niveaux pour atteindre
# la racine 04_classifier/
_HIVE_DIR = pathlib.Path(__file__).resolve().parent.parent
_CLASSIFIER_ROOT = _HIVE_DIR.parent

for _path in (str(_CLASSIFIER_ROOT), str(_HIVE_DIR)):
    if _path not in sys.path:
        sys.path.insert(0, _path)
