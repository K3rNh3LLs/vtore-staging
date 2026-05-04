#!/usr/bin/env python3
"""
Lanceur du verifier HIVE Drop 2 — Classifier amont V-Tore.

Pourquoi ce script plutôt que `python3 -m verifier.engine` direct
-----------------------------------------------------------------
Le répertoire `04_classifier/hive/` n'est pas un package Python
importable depuis l'extérieur (le préfixe numérique de `04_classifier`
empêche l'import sous la forme `04_classifier.hive.verifier.engine`).

On résout proprement le problème en faisant figurer ce répertoire
dans sys.path AVANT d'appeler `verifier.engine.main()`. Le module
`verifier` devient alors un package top-level, exactement comme
`hive.verifier` l'est dans le Drop 1 du Core.

Usage :
    python3 04_classifier/hive/run_verifier.py [--quiet] [--json out.json]

Code de sortie :
    0 → toutes les claims tiennent.
    1 → au moins une claim réfutée.
    2 → erreur de chargement / schéma.
"""

from __future__ import annotations

import pathlib
import sys


def _bootstrap() -> None:
    """Insère 04_classifier/ et 04_classifier/hive/ dans sys.path."""
    hive_dir = pathlib.Path(__file__).resolve().parent
    classifier_dir = hive_dir.parent
    for path in (str(classifier_dir), str(hive_dir)):
        if path not in sys.path:
            sys.path.insert(0, path)


def main() -> int:
    _bootstrap()
    # Import après bootstrap : `verifier` doit être visible top-level.
    from verifier.engine import main as engine_main  # type: ignore[import-not-found]
    return engine_main()


if __name__ == "__main__":
    sys.exit(main())
