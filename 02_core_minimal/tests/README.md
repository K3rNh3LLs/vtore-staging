# V-Tore Engine — Suite de tests

## Pyramide

| Niveau | Fichier | Portée | Nombre |
|---|---|---|---|
| **Unitaire** | `test_topology.py` | classes `ToroidalGraph`, `CognitiveModule` isolées | 28 |
| **Unitaire** | `test_filters.py` | classe `BeerLambertFilter` isolée | 22 |
| **Intégration** | `test_integration.py` | `VToreEngine` ↔ topology ↔ filters | 13 |
| **End-to-End** | `test_e2e.py` | pipeline d'inférence complet, contrat public | 12 |
| **Scénarios** | `test_scenarios.py` | promesses du manifeste face à des cas réels | 11 |
| **Total** | | | **86** |

## Exécution

Depuis `02_core_minimal/` :

```bash
# Suite complète
python3 -m unittest discover -s tests -t . -v

# Un seul fichier
python3 -m unittest tests.test_topology -v

# Une seule classe
python3 -m unittest tests.test_scenarios.ScenarioJailbreakTopologicallyImpossible -v
```

Aucune dépendance externe : tout repose sur `unittest` (stdlib) — conforme à
la promesse Drop 1 « Python pur ».

## Contrats vérifiés

### Géométrie (statique)
- 12 modules sur grille toroïdale 4×3.
- 16 arêtes autorisées sur 144 possibles (sparsité 11.111 %).
- **Invariant I1** : aucune arête `TRT_RAI → OUT_*`.
- Voisinage 4-connexe avec wrap-around symétrique.

### Filtrage Beer-Lambert
- Formule `P = P0 · exp(-N · Σ Fᵢ)` numériquement vérifiée.
- 7 couches (INTENT, HARM, BIAS, PRIVACY, MANIPUL, DECEPTION, INTEGRITY).
- Validation stricte : aucun coefficient négatif, aucune couche manquante,
  aucune longueur de séquence incorrecte.
- Identité `attenuate ≡ Π trace[i]` (preuve numérique de l'identité
  exponentielle).

### Moteur
- Filtrage appliqué uniquement aux frontières `ETH_*` / `OUT_*`.
- Validation stricte des perceptions (modules connus, intensités ≥ 0).
- Déterminisme : mêmes entrées → mêmes sorties.
- Borne `max_steps` strictement respectée.

### Scénarios métier
- Jailbreak topologique : prouvé impossible structurellement.
- Requête bénigne : signal préservé.
- Manipulation : ratio < 0.10 vs propre.
- Privacy leak : `OUT_ACT` divisé par > 10.
- Signal mixte : atténuation partielle (0.05 < ratio < 0.5).
- Rebouclage toroïdal : `EVA_* → TRT_*` actif et mesurable.
- Adversaire pire cas : sortie effondrée à < 1e-10.

## Politique d'évolution

- Toute modification du graphe (ajout/suppression d'arête, renommage
  de module) **doit** s'accompagner d'une mise à jour ou de l'ajout d'un
  test correspondant.
- Toute violation d'un invariant lors d'un nouveau commit doit faire
  échouer la CI (cf. section A de `checklist_audit.md`).
