"""
Checks de vérification du HIVE Drop 2 (Classifier amont).

Chaque module exporte des fonctions appelées par l'engine selon le
champ `check` de claims.yaml. Une fonction de check :
    - prend en argument une instance de CheckContext (qui fournit le
      classifieur de référence, le pipeline composé, et un PRNG seedé) ;
    - renvoie une CheckResult : passed: bool, evidence: str, metrics: dict.

Aucune assertion : un check qui détecte une violation renvoie passed=False
avec une evidence explicite. C'est l'engine qui agrège.

Modules :
    - contract.py    : checks niveau A (inconditionnels, contrat scellé).
    - behavioral.py  : checks niveau B (heuristique de la baseline).
"""
