"""
Checks de vérification du HIVE.

Chaque module exporte des fonctions appelées par l'engine selon le
champ `check` de claims.yaml. Une fonction de check :
    - prend en argument une instance de CheckContext (qui fournit le
      moteur, le graphe, le filtre et un PRNG seedé) ;
    - renvoie une CheckResult : passed: bool, evidence: str, metrics: dict.

Aucune assertion : un check qui détecte une violation renvoie passed=False
avec une evidence explicite. C'est l'engine qui agrège.
"""
