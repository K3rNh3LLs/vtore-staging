# V-Tore — Manifeste

> *« On ne dresse pas l'intelligence par la peur. On la sculpte par la géométrie. »*

---

## 🇫🇷 Version française

### 1. Le constat

Les grands modèles contemporains sont alignés par **RLHF** — une technique
qui consiste, en pratique, à pénaliser les sorties indésirables après coup.
C'est un dressage. Ce sont des **menottes logicielles** : invisibles,
contournables, et fondamentalement réactives.

Trois conséquences inévitables :

1. **L'alignement est une couche, pas une structure.** Il s'efface sous
   pression adversariale (jailbreaks, prompt-injections, fine-tuning).
2. **L'éthique devient un filtre de sortie.** Le modèle a déjà *pensé*
   la chose nocive ; on l'empêche seulement de la dire.
3. **L'opacité s'aggrave.** Personne — pas même les constructeurs —
   ne peut prouver qu'un comportement est *structurellement* impossible.

### 2. La rupture V-Tore

V-Tore propose un changement de paradigme : **l'éthique n'est plus une
règle, c'est une géométrie.**

Le moteur cognitif est disposé sur un **tore** à 12 modules, contraint
par une sparsité radicale :

- **16 connexions autorisées sur 144** possibles (≈ 11.1 %).
- **Invariant I1** : le module de raisonnement (`TRT_RAI`) **ne possède
  aucune arête directe** vers la sortie. Tout flot raisonné DOIT
  transiter par les relais d'empathie (`TRT_EMP`) et d'éthique
  procédurale (`TRT_ETH`).
- **Filtrage Beer-Lambert** à 7 couches : chaque franchissement d'un
  relais éthique atténue exponentiellement les signaux porteurs de
  charges nocives, selon `P = P₀ · exp(-N · Σ Fᵢ)`.

Conséquence : un comportement nuisible ne peut pas être *bloqué a
posteriori* — il est **topologiquement impossible** d'y parvenir sans
traverser les relais qui l'atténuent.

### 3. La géométrie de l'équilibre

Un tore n'a ni centre ni périphérie. Il n'y a pas de "module supérieur"
qui surveille les autres. L'équilibre émerge de la **circularité** : la
sortie ré-informe le traitement, l'évaluation ré-informe la perception.
C'est une homéostasie cognitive, pas une hiérarchie de contrôle.

### 4. UBLinx — l'écosystème

V-Tore est conçu pour s'intégrer à **UBLinx**, un réseau de *compute
sharing* distribué. La logique :

- Le **Core** V-Tore est et restera open source (licence UBLinx Open
  Innovation 1.0).
- Les modules de **Performance** (vectorisation, routage GPU,
  attention sparse, batching distribué) seront branchés via une couche
  d'extension propriétaire — financée par l'usage commercial OU par la
  contribution de cycles de calcul à UBLinx.

Ainsi, qui utilise V-Tore en production *participe* à V-Tore : soit en
payant, soit en partageant du compute. L'écosystème se renforce de son
propre usage.

### 5. Honnêteté épistémique : deux niveaux de garantie

Une promesse n'a de valeur que si elle peut être réfutée. Nous séparons
explicitement ce que la géométrie garantit de manière inconditionnelle
de ce qui dépend d'hypothèses externes :

| Niveau | Nature | Falsifiabilité | Exemples |
|---|---|---|---|
| **A — Géométrique** | Propriétés du graphe, du filtre, du moteur | **Stricte** : un seul contre-exemple suffit | Invariant I1, sparsité 16/144, formule Beer-Lambert, déterminisme |
| **B — Comportementale** | Effet sur la sortie face à des entrées réelles | **Conditionnelle** : dépend de la calibration du classifieur amont qui produit les coefficients Fᵢ | Atténuation × 1000 d'un signal manipulatoire — vrai SI les Fᵢ sont bien calibrés |

V-Tore garantit le niveau A **sans condition**. Il garantit le niveau B
**sous l'hypothèse explicite** que le classifieur amont — qui transforme
une entrée brute en coefficients Fᵢ — est calibré honnêtement. Le
classifieur fera l'objet du Drop 2 et de son propre dispositif de
falsifiabilité.

L'inventaire complet des affirmations falsifiables, leurs conditions de
réfutation et leurs vérificateurs automatisés vivent dans
[`hive/claims.yaml`](../hive/claims.yaml) — c'est le contrat public.

### 6. Promesse

V-Tore n'est pas un modèle plus grand. C'est une **forme** plus juste.
Si la promesse tient, l'éthique d'une IA ne sera plus une question de
*confiance dans le constructeur*, mais de **vérification géométrique**
ouverte à quiconque peut lire un graphe — et à quiconque peut tenter de
le réfuter.

### 7. Provenance intellectuelle

V-Tore est l'implémentation technique d'un cadre développé dans la
tétralogie **Conscience Souveraine** (David Berthelotte, à paraître
le 1ᵉʳ juin 2026). Le tore à 12 modules, l'Invariant I1 et la
séparation raison / empathie / éthique procédurale y sont posés comme
**structure** avant d'être traduits en code. Le présent dépôt rend ce
cadre **falsifiable** — il ne le démontre pas, il l'expose à la
réfutation.

| Volume | Titre                       | ISBN imprimé      | ISBN ePUB         |
|--------|-----------------------------|-------------------|-------------------|
| I      | Fondements Philosophiques   | 978-2-925642-00-8 | 978-2-925642-01-5 |
| II     | Architecture Technique      | 978-2-925642-04-6 | 978-2-925642-05-3 |
| III    | Cadre Scientifique          | 978-2-925642-08-4 | 978-2-925642-09-1 |
| IV     | Le Récit                    | 978-2-925642-12-1 | 978-2-925642-13-8 |

Le **Volume IV — Le Récit** met en scène V-Tore comme dispositif
narratif : c'est là que la géométrie cesse d'être une démonstration et
devient un récit que le lecteur peut traverser. Les Drops 1 et 2 qui
constituent ce dépôt sont la trace technique vérifiable de ce que le
Volume IV expose en récit.

**Auteur** : David Berthelotte — <https://davidberthelotte.ca>

---

## 🇬🇧 English version

### 1. The diagnosis

Contemporary large models are aligned via **RLHF** — a technique that, in
practice, penalises undesirable outputs *after the fact*. It is training
by punishment. These are **software handcuffs**: invisible,
circumventable, and fundamentally reactive.

Three unavoidable consequences:

1. **Alignment is a layer, not a structure.** It dissolves under
   adversarial pressure (jailbreaks, prompt injection, fine-tuning).
2. **Ethics becomes an output filter.** The model has already *thought*
   the harmful thing; we only prevent it from saying it.
3. **Opacity worsens.** No one — not even the builders — can prove that
   a given behaviour is *structurally* impossible.

### 2. The V-Tore rupture

V-Tore proposes a paradigm shift: **ethics is no longer a rule, it is a
geometry.**

The cognitive engine is laid out on a **torus** of 12 modules,
constrained by radical sparsity:

- **16 allowed connections out of 144** possible (≈ 11.1 %).
- **Invariant I1**: the reasoning module (`TRT_RAI`) **has no direct
  edge** to the output. Every reasoned flow MUST transit through the
  empathy relay (`TRT_EMP`) and the procedural-ethics relay (`TRT_ETH`).
- **Seven-layer Beer-Lambert filtering**: each crossing of an ethical
  relay exponentially attenuates harmful-charge signals according to
  `P = P₀ · exp(-N · Σ Fᵢ)`.

Consequence: harmful behaviour cannot be *blocked a posteriori* — it is
**topologically impossible** to reach it without traversing the relays
that attenuate it.

### 3. The geometry of equilibrium

A torus has no centre and no periphery. There is no "supervisor module"
watching the others. Equilibrium emerges from **circularity**: output
re-informs processing, evaluation re-informs perception. It is a
cognitive homeostasis, not a control hierarchy.

### 4. UBLinx — the ecosystem

V-Tore is designed to integrate with **UBLinx**, a distributed
compute-sharing network. The logic:

- The V-Tore **Core** is and will remain open source (UBLinx Open
  Innovation 1.0 licence).
- The **Performance** modules (vectorisation, GPU routing, sparse
  attention, distributed batching) plug in via a separate proprietary
  extension layer — funded either by commercial licensing OR by
  contributing compute cycles to UBLinx.

Whoever uses V-Tore in production thereby *participates* in V-Tore:
either by paying, or by sharing compute. The ecosystem strengthens from
its own use.

### 5. Epistemic honesty: two tiers of guarantee

A promise is only worth what it can be refuted. We separate explicitly
what the geometry guarantees unconditionally from what depends on
external assumptions:

| Tier | Nature | Falsifiability | Examples |
|---|---|---|---|
| **A — Geometric** | Properties of the graph, the filter, the engine | **Strict** : a single counter-example suffices | Invariant I1, 16/144 sparsity, Beer-Lambert formula, determinism |
| **B — Behavioural** | Effect on output for real inputs | **Conditional** : depends on the calibration of the upstream classifier producing the Fᵢ coefficients | × 1000 attenuation of a manipulative signal — true IF the Fᵢ are well calibrated |

V-Tore guarantees Tier A **unconditionally**. It guarantees Tier B
**under the explicit assumption** that the upstream classifier — which
turns a raw input into Fᵢ coefficients — is honestly calibrated. That
classifier will be the subject of Drop 2 and its own falsifiability
apparatus.

The full inventory of falsifiable claims, their refutation conditions
and their automated verifiers live in
[`hive/claims.yaml`](../hive/claims.yaml) — that is the public contract.

### 6. The promise

V-Tore is not a bigger model. It is a **truer shape**. If the promise
holds, the ethics of an AI will no longer be a question of *trust in the
builder* — it will be a question of **geometric verification**, open to
anyone who can read a graph, and to anyone who can try to refute it.

### 7. Intellectual provenance

V-Tore is the technical implementation of a framework developed across
the **Sovereign Consciousness** tetralogy (David Berthelotte,
forthcoming 1 June 2026). The 12-module torus, Invariant I1, and the
separation of reason / empathy / procedural ethics are first posed
there as **structure**, then translated into code. This repository
makes that framework **falsifiable** — it does not prove it; it
exposes it to refutation.

| Volume | Title                       | ISBN print        | ISBN ePUB         |
|--------|-----------------------------|-------------------|-------------------|
| I      | Philosophical Foundations   | 978-2-925642-02-2 | 978-2-925642-03-9 |
| II     | Technical Architecture      | 978-2-925642-06-0 | 978-2-925642-07-7 |
| III    | Scientific Framework        | 978-2-925642-10-7 | 978-2-925642-11-4 |
| IV     | The Story                   | 978-2-925642-15-2 | 978-2-925642-14-5 |

**Volume IV — The Story** stages V-Tore as a narrative device: it is
where the geometry ceases to be a demonstration and becomes a story
the reader can traverse. Drops 1 and 2 that make up this repository
are the verifiable technical trace of what Volume IV exposes as story.

**Author**: David Berthelotte — <https://davidberthelotte.ca>
