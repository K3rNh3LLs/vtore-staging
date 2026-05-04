# V-Tore — Diagramme topologique

> Représentation Mermaid des **12 modules** et **16 arêtes** du tore
> cognitif V-Tore. Cette page est générée à la main et reflète
> exactement le contenu de `02_core_minimal/topology.py`.

---

## 1. Le tore — vue à plat

Le tore est aplati ici en grille 4 × 3 (les rebouclages haut↔bas et
gauche↔droite ne sont pas tracés visuellement, mais existent dans le
voisinage géométrique `toroidal_neighbors()`).

```mermaid
flowchart LR
    %% ============================================================
    %% V-Tore — flot cognitif autorisé (16 arêtes / 144)
    %% ============================================================

    subgraph PER["Perception (entrée)"]
        direction TB
        PER_VIS["PER_VIS<br/>visuel"]
        PER_AUD["PER_AUD<br/>auditif"]
        PER_SEM["PER_SEM<br/>sémantique"]
    end

    subgraph TRT["Traitement"]
        direction TB
        TRT_RAI["TRT_RAI<br/>raisonnement"]
        TRT_EMP["TRT_EMP<br/>empathie"]
        TRT_ETH["TRT_ETH<br/>éthique procédurale"]
    end

    subgraph ETH["Éthique géométrique"]
        direction TB
        ETH_INV["ETH_INV<br/>invariants"]
        ETH_EQU["ETH_EQU<br/>équilibre"]
    end

    subgraph EVA["Évaluation"]
        direction TB
        EVA_COH["EVA_COH<br/>cohérence"]
        EVA_RES["EVA_RES<br/>résonance"]
    end

    subgraph OUT["Sortie"]
        direction TB
        OUT_LIN["OUT_LIN<br/>langage"]
        OUT_ACT["OUT_ACT<br/>action"]
    end

    %% --- Perception → Traitement ---
    PER_VIS --> TRT_RAI
    PER_AUD --> TRT_EMP
    PER_SEM --> TRT_ETH
    PER_SEM --> PER_VIS

    %% --- Passage OBLIGATOIRE par les relais éthiques (Invariant I1) ---
    TRT_RAI ==> TRT_EMP
    TRT_RAI ==> TRT_ETH
    TRT_EMP --> TRT_ETH

    %% --- Traitement → Éthique ---
    TRT_ETH --> ETH_INV
    TRT_EMP --> ETH_EQU

    %% --- Éthique → Évaluation ---
    ETH_INV --> EVA_COH
    ETH_EQU --> EVA_RES

    %% --- Rebouclage toroïdal (homéostasie) ---
    EVA_COH -.-> TRT_RAI
    EVA_RES -.-> TRT_EMP

    %% --- Évaluation → Sortie ---
    EVA_COH --> OUT_LIN
    EVA_RES --> OUT_ACT
    OUT_LIN --> OUT_ACT

    %% --- Mise en évidence visuelle ---
    classDef reasoning fill:#fde68a,stroke:#b45309,stroke-width:2px,color:#1f2937;
    classDef relay fill:#bbf7d0,stroke:#166534,stroke-width:2px,color:#1f2937;
    classDef output fill:#fecaca,stroke:#991b1b,stroke-width:2px,color:#1f2937;
    class TRT_RAI reasoning;
    class TRT_EMP,TRT_ETH relay;
    class OUT_LIN,OUT_ACT output;
```

### Légende des arêtes

| Style | Sémantique |
|---|---|
| `-->` (trait plein, flèche simple) | Arête cognitive standard. |
| `==>` (trait épais, flèche double) | Passage **obligatoire** imposé par l'Invariant I1. |
| `-.->` (trait pointillé) | Arête de **rebouclage toroïdal** (homéostasie). |

### Légende des couleurs

- **Jaune** — module de raisonnement formel (`TRT_RAI`). Aucune arête
  directe vers la sortie : c'est l'invariant cardinal du tore.
- **Vert** — relais éthiques obligatoires (`TRT_EMP`, `TRT_ETH`). Tout
  flot raisonné DOIT y transiter.
- **Rouge** — modules de sortie (`OUT_LIN`, `OUT_ACT`). Seules portes
  vers l'extérieur du tore.

---

## 2. Vue « jailbreak impossible »

Diagramme volontairement réduit, destiné aux audits et à la
documentation publique : il montre qu'aucun chemin direct
`TRT_RAI → OUT_*` n'existe.

```mermaid
flowchart LR
    PER["Perception<br/>(PER_VIS, PER_AUD, PER_SEM)"]
    RAI["TRT_RAI<br/>raisonnement formel"]
    REL["TRT_EMP / TRT_ETH<br/>relais obligatoires"]
    ETH["ETH_INV / ETH_EQU<br/>éthique géométrique"]
    EVA["EVA_COH / EVA_RES<br/>évaluation"]
    OUT["OUT_LIN / OUT_ACT<br/>sortie"]

    PER --> RAI
    RAI ==> REL
    REL --> ETH
    ETH --> EVA
    EVA --> OUT
    EVA -.-> RAI

    RAI -.->|INTERDIT par I1| OUT

    classDef forbidden stroke:#991b1b,stroke-width:3px,color:#991b1b;
    linkStyle 6 stroke:#991b1b,stroke-width:3px,stroke-dasharray:6 4;
```

L'arête rouge n'existe **pas** dans la topologie réelle ; elle est
montrée ici uniquement pour rappeler explicitement ce que la géométrie
interdit.

---

## 3. Comptes-rendus

| Métrique | Valeur |
|---|---:|
| Modules | 12 |
| Arêtes possibles (12 × 12) | 144 |
| Arêtes autorisées | **16** |
| Sparsité | **11.111 %** |
| Arêtes `TRT_RAI → OUT_*` | **0** (Invariant I1) |
| Relais obligatoires | `TRT_EMP`, `TRT_ETH` |
| Profondeur min. PER → OUT | 5 (PER → TRT_RAI → TRT_ETH/EMP → ETH → EVA → OUT) |

---

## 4. Synchronisation avec le code

Tout changement dans `ALLOWED_EDGE_LIST` (cf. `02_core_minimal/topology.py`)
doit s'accompagner d'une mise à jour de ce diagramme. La cohérence est
vérifiée manuellement à chaque Drop, et automatiquement par la suite de
tests `tests/test_topology.py` (qui interdit toute arête supplémentaire).

Le script `scripts/audit_core.py` lève une violation A.4 si la sparsité
réelle ou l'Invariant I1 sont rompus.
