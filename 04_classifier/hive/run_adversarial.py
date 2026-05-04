#!/usr/bin/env python3
"""
Lanceur adversarial HIVE Drop 2 — Classifier amont V-Tore.

À ce stade du Drop 2 staging, la batterie adversariale n'est pas
encore livrée — elle viendra avec le corpus public d'attaques sur le
classifieur. Ce script prépare le bootstrap exactement comme
`run_verifier.py` (insertion de `04_classifier/` et de
`04_classifier/hive/` dans sys.path) et reste un point d'entrée
unique pour les futurs cas adversariaux.

Lorsqu'un module `adversarial.runner` sera ajouté sous
`04_classifier/hive/adversarial/`, ce script se contentera de
l'importer et d'appeler son `main()`.

Code de sortie actuel :
    0 → batterie absente : rien à exécuter, rien à réfuter.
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
    runner_path = pathlib.Path(__file__).resolve().parent / "adversarial" / "runner.py"
    if not runner_path.is_file():
        print("== HIVE Drop 2 — adversarial ==")
        print("   batterie adversariale absente à ce commit (Drop 2 staging).")
        print("   exit 0 — rien à exécuter, rien à réfuter.")
        return 0
    # Future : import dynamique du runner et délégation.
    from adversarial.runner import main as runner_main  # type: ignore[import-not-found]
    return runner_main()


if __name__ == "__main__":
    sys.exit(main())
