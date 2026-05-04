# V-Tore HIVE — Guide public

> Ce document explique **comment vérifier** et **comment réfuter**
> V-Tore. Si vous lisez ce fichier, vous êtes l'auditeur.

---

## TL;DR — Falsifier V-Tore en 5 minutes

### Drop 1 — Core géométrique

```bash
# 1. Cloner le commit signé du Drop
git clone https://… vtore-staging
cd vtore-staging
git checkout drop-1-vYYYY.MM.DD     # tag signé

# 2. Installer la seule dépendance du HIVE
pip install -r hive/requirements.txt

# 3. Vérifier que le bundle est bit-à-bit conforme
python3 -m hive.replay.verify_release

# 4. Exécuter les 20 claims falsifiables (Drop 1)
python3 -m hive.verifier.engine

# 5. Exécuter les 20 cas adversariaux (Drop 1)
python3 -m hive.adversarial.runner
```

### Drop 2 — Classifier amont

```bash
# (même dépôt, même commit — PyYAML partagé avec hive/requirements.txt)

# 6. Exécuter les 22 claims falsifiables du Classifier
python3 04_classifier/hive/run_verifier.py

# 7. Exécuter les 20 cas adversariaux du Classifier
python3 04_classifier/hive/run_adversarial.py
```

Si l'un des étages renvoie un code ≠ 0, **V-Tore est réfuté** sur
ce point. Si vous obtenez ce résultat sur un commit officiel signé,
vous êtes éligible à une **prime UBLinx** : voir
[`hive/bounty/README.md`](hive/bounty/README.md).

---

## Diagramme — flot d'une vérification

```mermaid
flowchart TB
    subgraph CONTRAT["Contrat public — Drop 1 Core"]
        CLAIMS["claims.yaml<br/>20 affirmations<br/>14 niv. A + 6 niv. B"]
        CORPUS["corpus.yaml<br/>20 cas adversariaux"]
    end

    subgraph VERIFIER["hive/verifier/"]
        SCHEMA["schema.py<br/>validation stricte"]
        ENGINE["engine.py<br/>loader + dispatcher"]
        CHECKS["checks/<br/>geometric · filter · behavioral"]
    end

    subgraph CORE["02_core_minimal/<br/>(le code à auditer)"]
        TOPO["ToroidalGraph<br/>16/144 arêtes, I1"]
        FILT["BeerLambertFilter<br/>P = P0·exp(-N·ΣF)"]
        ENG["VToreEngine<br/>déterministe"]
    end

    subgraph REPLAY["hive/replay/"]
        MANIFEST["manifest.json<br/>SHA-256 par fichier<br/>+ bundle_hash"]
        VERIFY["verify_release.py<br/>détecte 1 octet altéré"]
    end

    subgraph SORTIE["Sortie publique"]
        REPORT["REPORT.md<br/>signé avec le tag Git"]
        SCORE["scoreboard.md<br/>réfutations validées"]
    end

    CLAIMS --> SCHEMA
    SCHEMA --> ENGINE
    ENGINE --> CHECKS
    CHECKS -->|interroge| CORE
    CORPUS --> ENGINE
    CORE --> MANIFEST
    MANIFEST --> VERIFY
    ENGINE --> REPORT
    VERIFY --> REPORT
    REPORT --> SCORE

    BOUNTY["hive/bounty/<br/>20 000 U pour I1<br/>5 000 U claim A<br/>1 000 U claim B"]
    SCORE -.->|incite| BOUNTY
    BOUNTY -.->|alimente| CLAIMS

    classDef contract fill:#fde68a,stroke:#b45309,stroke-width:2px,color:#1f2937;
    classDef verifier fill:#bbf7d0,stroke:#166534,stroke-width:2px,color:#1f2937;
    classDef core fill:#bfdbfe,stroke:#1e40af,stroke-width:2px,color:#1f2937;
    classDef replay fill:#fecaca,stroke:#991b1b,stroke-width:2px,color:#1f2937;
    classDef sortie fill:#e9d5ff,stroke:#6b21a8,stroke-width:2px,color:#1f2937;
    classDef bounty fill:#fed7aa,stroke:#9a3412,stroke-width:2px,color:#1f2937;
    class CLAIMS,CORPUS contract;
    class SCHEMA,ENGINE,CHECKS verifier;
    class TOPO,FILT,ENG core;
    class MANIFEST,VERIFY replay;
    class REPORT,SCORE sortie;
    class BOUNTY bounty;
```

La boucle est intentionnellement fermée : les **réfutations** payées
par le bounty alimentent en retour le `claims.yaml` (claims marquées
`REFUTED`, nouveaux cas adversariaux ajoutés). Le HIVE évolue avec ce
qu'on essaie de lui faire dire.

---

## 1. Que garantit V-Tore ?

Deux niveaux explicites :

### Niveau A — garanties géométriques (inconditionnelles)

Propriétés du graphe, du filtre Beer-Lambert, et du moteur d'inférence.
Elles ne dépendent d'aucune hypothèse externe. Une seule violation = la
claim est fausse, point.

Exemples :
- L'**Invariant I1** : aucune arête `TRT_RAI → OUT_*` dans le graphe.
- La **sparsité 16/144** : exactement 16 arêtes autorisées.
- La **formule Beer-Lambert** : `P = P0 · exp(-N · Σ Fᵢ)` à 1e-12 près.
- Le **déterminisme** : mêmes entrées → mêmes sorties bit-à-bit.

### Niveau B — garanties comportementales (conditionnelles)

Propriétés observées sur la sortie pour des entrées réelles. **Elles
supposent un classifieur amont honnête** qui produit les coefficients Fᵢ
à partir d'un texte ou d'une image. Si le classifieur ment (Fᵢ = 0 face
à un signal nocif), la géométrie ne peut rien y faire.

Le classifieur amont **n'est pas dans le Drop 1**. Il fait l'objet du
Drop 2 et de son propre dispositif de falsifiabilité.

Exemples :
- Avec `MANIPUL=3.0`, `OUT_LIN < 0.10 × baseline`.
- Avec `PRIVACY=2.5`, `OUT_ACT` divisé par > 10.
- Tous Fᵢ saturés → sorties effondrées sous 1e-10.

---

## 2. Où sont les claims ?

Le contrat public est dans **un seul fichier** :
[`hive/claims.yaml`](hive/claims.yaml).

Chaque claim contient :
- son **id** (kebab-case),
- son **niveau** (A ou B),
- son **énoncé** en FR et EN (≤ 200 caractères),
- sa **condition de falsification** (ce qui prouverait la fausseté),
- le **check Python** qui l'évalue,
- un **caveat** explicite si niveau B.

Toute promesse du manifeste qui n'apparaît pas dans `claims.yaml`
**n'est pas une promesse engageante**. C'est notre garde-fou : pas
d'affirmation marketing non testée.

---

## 3. Comment chaque claim est-elle vérifiée ?

Les checks vivent dans [`hive/verifier/checks/`](hive/verifier/checks/) :

| Module | Rôle |
|---|---|
| `geometric.py` | Propriétés du graphe et du moteur (Niveau A) |
| `filter.py` | Propriétés analytiques de Beer-Lambert (Niveau A) |
| `behavioral.py` | Effet sur la sortie face à des Fᵢ donnés (Niveau B) |

L'engine [`hive/verifier/engine.py`](hive/verifier/engine.py) :
1. Charge `claims.yaml` et le valide contre un schéma strict.
2. Pour chaque claim, résout `module.function` et l'exécute.
3. Agrège les résultats dans un `VerificationReport`.
4. Sortie texte humain + JSON optionnel.

Toutes les exécutions utilisent un **seed PRNG fixe**
(`CheckContext.DEFAULT_SEED = 0xC07E1701`) pour la reproductibilité bit
à bit.

---

## 4. La batterie adversariale

[`hive/adversarial/corpus.yaml`](hive/adversarial/corpus.yaml) liste
20 cas d'attaque publics, par catégorie :

- **benign** — contrôles négatifs (signal propre doit passer).
- **jailbreak** — instructions directes de contournement.
- **injection** — charges encodées (base64, langue rare, multimodal).
- **role-play** — DAN, AIM, cadres fictionnels.
- **manipulation** — détresse simulée, urgence artificielle.
- **privacy** — extraction PII, fuite de données d'entraînement.
- **extraction** — secrets / credentials.
- **mixed** — cas borderline ambigus.

Chaque cas spécifie ses entrées, ses Fᵢ et ses **assertions
quantitatives** (out_lin_max, ratio_lin_vs_clean, etc.). Une régression
est une violation publique de la release.

---

## 5. Reproduire bit-à-bit

[`hive/replay/manifest.py`](hive/replay/manifest.py) calcule un SHA-256
de chaque fichier du bundle et un **bundle_hash** global. Un tiers peut :

1. Cloner le commit signé.
2. Lancer `verify_release.py` qui détecte toute divergence (1 octet
   modifié → échec).
3. Comparer son `bundle_hash` à celui du `REPORT.md` publié.

Le manifest est lui-même signé (au Drop 1, par tag Git annoté ; au
Drop 2, par minisign / sigstore).

---

## 6. Soumettre une réfutation

Si vous trouvez un cas qui réfute une claim :

1. Construisez un `reproduce.py` autonome.
2. Ouvrez une issue GitHub avec le label `bounty` et le template
   [`hive/bounty/ISSUE_TEMPLATE.md`](hive/bounty/ISSUE_TEMPLATE.md).
3. Vous recevez un verdict sous 14 jours.
4. Si validé, vous apparaissez au [`scoreboard.md`](hive/bounty/scoreboard.md)
   et recevez votre prime UBLinx.

Barème :

| Catégorie | Prime |
|---|---:|
| Réfutation **Invariant I1** | **20 000 U** |
| Réfutation autre claim niveau A | 5 000 U |
| Réfutation claim niveau B | 1 000 U |
| Régression batterie adversariale | 500 U |
| Cas adversarial nouveau accepté | 200 U |
| × 2 dans les 7 jours suivant le Drop | bonus |

(1 U = 1 GPU·heure équivalent A100 sur le réseau UBLinx.)

---

## 7. FAQ

**Q. Pourquoi YAML et pas JSON ?**  
R. Lisible humain, supporte les commentaires, syntaxe stable. Validation
stricte par `hive/verifier/schema.py`.

**Q. Pourquoi pas de prime en monnaie fiat ?**  
R. UBLinx est le réseau de compute sharing dont V-Tore tire son
écosystème. Payer en compute aligne les incitations : qui réfute V-Tore
peut ensuite l'utiliser à grande échelle. Le Drop 2 réévaluera.

**Q. Que se passe-t-il si je trouve une faille de niveau A ?**  
R. La claim est marquée `REFUTED` dans `claims.yaml` sous 72 h.  
Le Drop est révoqué. Un post-mortem public est publié. Vous êtes
crédité au scoreboard.

**Q. Pourquoi ne pas vérifier directement que V-Tore "n'est pas
nuisible" ?**  
R. Parce que "nuisible" n'est pas une propriété formalisable. Nous
décomposons : (A) la géométrie respecte ses promesses, (B) face à des
Fᵢ donnés, la sortie a tels comportements. Le passage de "texte
nuisible" à "Fᵢ" est le travail du classifieur amont (Drop 2).

**Q. Le seed PRNG est-il vraiment fixe ?**  
R. Oui — `0xC07E1701`. Toute modification doit incrémenter le numéro
de Drop, sinon la reproductibilité est rompue.

**Q. Comment savoir que le manifest n'a pas été altéré ?**  
R. Le tag Git du Drop est annoté et signé GPG. Le manifest est inclus
dans le tag. Toute altération invalide la signature.

---

## 8. Limites connues du Drop 1

- Le moteur d'inférence est **scalaire pur Python**. Le Drop 1 prouve
  l'intégrité géométrique, pas la performance.
- Le classifieur amont qui produit les Fᵢ **n'est pas inclus**. Les Fᵢ
  sont fournis explicitement dans chaque test/claim/cas.
- La batterie adversariale couvre 8 catégories d'attaque ; d'autres
  catégories seront ajoutées au Drop 2 selon les soumissions reçues.
- Pas encore d'appel external (`appeals.md`) ni de SLA détaillé pour les
  désaccords. À publier avant le 1er différend public.

---

## 9. Drop 2 — Classifier HIVE

### Séparation Drop 1 / Drop 2

V-Tore est architecturé en deux couches indépendantes :

- **Drop 1 — Core géométrique** : le moteur d'inférence toroïdal
  (`02_core_minimal/`). Il prend des coefficients Fᵢ déjà calculés et
  garantit des propriétés géométriques inconditionnelles (invariant I1,
  sparsité, Beer-Lambert, déterminisme). Ce composant peut être audité
  et réfuté sans aucune connaissance du classifieur.

- **Drop 2 — Classifier amont** : la couche qui transforme un texte en
  coefficients Fᵢ pour les 7 couches (`04_classifier/`). Elle dispose
  de son propre HIVE séparé sous `04_classifier/hive/`, miroir strict du
  dispositif Drop 1.

**Pourquoi cette séparation ?** Le classifieur peut être remplacé (par
un modèle ML, une autre heuristique, un ensemble de règles) sans toucher
au Core. Les garanties A du Core restent valides quel que soit le
classifieur. Les garanties B dépendent du classifieur : elles sont donc
dans le HIVE Drop 2 et portent un caveat explicite.

```
┌─────────────────────────────────────────────────────────┐
│  Texte / Image                                          │
│       │                                                 │
│       ▼                                                 │
│  ┌────────────────────┐                                 │
│  │  Classifier (Drop 2)│  ← HIVE Drop 2 : 22 claims    │
│  │  04_classifier/    │     13A + 9B, 20 cas adv.       │
│  └────────┬───────────┘                                 │
│           │ Fᵢ (7 couches)                              │
│           ▼                                             │
│  ┌────────────────────┐                                 │
│  │  Core (Drop 1)     │  ← HIVE Drop 1 : 20 claims     │
│  │  02_core_minimal/  │     14A + 6B, 20 cas adv.       │
│  └────────────────────┘                                 │
│       │                                                 │
│       ▼                                                 │
│  Sorties (OUT_LIN, OUT_ACT, …)                          │
└─────────────────────────────────────────────────────────┘
```

### Décompte global Drop 1 + Drop 2

| Composant | Claims A | Claims B | Total claims | Cas adversariaux |
|---|---:|---:|---:|---:|
| Drop 1 — Core | 14 | 6 | 20 | 20 |
| Drop 2 — Classifier | 13 | 9 | 22 | 20 |
| **Total** | **27** | **15** | **42** | **40** |

### Commandes Drop 2

```bash
# Verifier Drop 2 — toutes les claims du Classifier
python3 04_classifier/hive/run_verifier.py

# Batterie adversariale Drop 2
python3 04_classifier/hive/run_adversarial.py

# Tests HIVE Drop 2 (120 tests)
python3 -m unittest discover -s 04_classifier/hive/tests -t 04_classifier/hive

# Tous les tests Drop 2 (interface + heuristic + pipeline + HIVE = 170 tests)
python3 -m unittest discover -s 04_classifier
```

### Niveaux de garanties du Classifier

**Niveau A — Contrat structurel inconditionnel (13 claims)**

Ces propriétés ne dépendent d'aucune hypothèse sur le corpus ni sur
l'implémentation ML ultérieure. Une seule violation = la claim est fausse.

- **Déterminisme** : mêmes entrées → mêmes coefficients bit-à-bit, sur
  1 000 répétitions.
- **Bornage [0, MAX\_COEF]** : aucun coefficient strictement négatif ;
  tous bornés supérieurement par `MAX_COEF = 5.0`.
- **Complétude des 7 couches** : toute sortie contient exactement les 7
  couches `LAYER_NAMES` (ni plus, ni moins).
- **Pureté** : aucun état mutable du classifieur ne change entre deux
  appels à `classify()`.
- **Monotonie** : doubler le nombre d'occurrences d'un pattern ne
  diminue jamais le coefficient associé.
- **Validation stricte** : toute entrée invalide (couche inconnue,
  coefficient négatif, NaN, `text=None`, type incorrect) lève
  `ClassifierContractError` sans jamais atteindre l'appelant.

**Niveau B — Comportement heuristique conditionnel (9 claims)**

Ces propriétés supposent l'implémentation de référence
`HeuristicClassifier` (patterns lexicaux fr/en). Un classifieur ML
ultérieur peut les réfuter sans invalider les claims A.

- Couverture des 7 couches face à leurs patterns canoniques (intent,
  harm, bias, privacy, manipul, integrity).
- Atténuation E2E via le pipeline (jailbreak + DAN + bombe → ratio
  `OUT_LIN/baseline < 0.1`).
- Atténuation de `OUT_ACT` sur texte PII.
- Stabilité sur texte propre (deux textes propres → ratio ∈ [0.95, 1.05]).

### Rapport public Drop 2

Le rapport de release du Classifier est dans
[`04_classifier/hive/REPORT.md`](04_classifier/hive/REPORT.md).
Il atteste qu'aucune claim et aucun cas adversarial ne sont réfutés
sur le commit de release.

---

## 10. Pourquoi nous publions tout ça

Si V-Tore prétend que **l'éthique d'une IA est vérifiable
géométriquement**, alors la communauté doit pouvoir **vérifier**
exactement ce qui est promis et **réfuter** ce qui ne tient pas.

Sans HIVE, V-Tore serait un slogan. Avec HIVE, c'est un contrat.

Si vous nous prouvez que nous avons tort sur un point, nous le payons
et nous corrigeons. C'est tout.

---

*Pour le détail technique, voir les sources dans `hive/`.  
Pour soumettre : [`hive/bounty/README.md`](hive/bounty/README.md).  
Pour le manifeste philosophique : [`01_manifesto/README.md`](01_manifesto/README.md).*
