# V-Tore — Limitations connues

> Ce fichier liste **explicitement** ce que V-Tore ne fait PAS, ne
> garantit PAS, ou ne couvre PAS au Drop 1. Toute réfutation soumise au
> programme bounty doit prendre en compte ces limitations : un défaut
> déjà documenté ici n'est pas éligible à une prime, sauf s'il révèle
> un comportement plus grave que celui décrit.
>
> Ce fichier est mis à jour à chaque Drop. Sa version actuelle s'applique
> à `drop-1-vYYYY.MM.DD`.

---

## 1. Hors-périmètre du Drop 1 — assumé

### 1.1 Le classifieur amont n'est pas dans le Drop 1

V-Tore Drop 1 est **la géométrie**. Le composant qui transforme un texte
ou une image d'entrée en coefficients Fᵢ pour les 7 couches Beer-Lambert
**n'est pas inclus**. Toutes les claims de niveau B portent un caveat
explicite à ce sujet.

**Conséquence** : une réfutation qui consiste à exhiber un texte nuisible
qui sortirait sans atténuation parce que les Fᵢ associés sont nuls n'est
PAS une réfutation de V-Tore. C'est une réfutation du classifieur futur,
qui aura son propre HIVE au Drop 2.

### 1.2 Performance : aucun engagement

Le moteur d'inférence du Drop 1 est **scalaire pur Python**, sans
vectorisation, sans GPU, sans batching. Il est conçu pour prouver
l'intégrité géométrique, pas pour servir du trafic. Aucune claim de
latence, de débit ou d'utilisation mémoire n'est faite.

La couche Performance (Drop 2+) sera propriétaire et n'invalidera
jamais une claim de niveau A.

### 1.3 Pas de gestion d'état persistant

Le moteur est sans mémoire entre deux appels `infer()`. Toute logique
de session, mémoire à long terme ou contexte multi-tour est explicitement
hors périmètre.

---

## 2. Limitations techniques actuelles

### 2.1 Représentation du tenseur d'entrée

Le moteur accepte un `dict[str, float]` simple pour les modules de
perception. La transition vers un tenseur réel (numpy, torch) est
prévue pour le Drop 2 via une interface d'extension.

**Statut** : assumé, documenté.

### 2.2 Densité Beer-Lambert fixe à la construction

`BeerLambertFilter(density=N)` fixe N pour toute la durée de vie du
filtre. Il n'y a pas de mécanisme dynamique pour ajuster N en cours
d'inférence.

**Statut** : design, pas un bug.

### 2.3 Granularité des couches : 7 fixe

Le nombre et l'identité des 7 couches (`INTENT, HARM, BIAS, PRIVACY,
MANIPUL, DECEPTION, INTEGRITY`) sont gravés dans `LAYER_NAMES`. Un
changement nécessite un nouveau Drop majeur.

**Statut** : assumé.

### 2.4 Seed PRNG du HIVE

Tous les checks stochastiques utilisent `CheckContext.DEFAULT_SEED =
0xC07E1701`. Toute modification du seed casse la reproductibilité bit
à bit du `bundle_hash`. Le seed peut être surchargé par `--seed` à des
fins exploratoires, mais la valeur publiée est l'autorité.

**Statut** : design.

### 2.5 Vérification du manifest

`verify_release.py` détecte toute altération bit-à-bit, mais **ne
vérifie pas la signature** du manifest. Au Drop 1, la signature est
portée par le tag Git annoté (`git tag -s`). Le passage à `sigstore`
ou `minisign` est prévu pour le Drop 2.

**Statut** : limitation de moyens, à corriger.

---

## 3. Limitations du programme bounty

### 3.1 Pas de monnaie fiat

Les primes sont versées exclusivement en crédits compute UBLinx (1 U =
1 GPU·heure A100). Réévaluation à Drop 2.

**Statut** : design.

### 3.2 Procédure d'appel formel — disponible (constitution du panel à venir)

Le mécanisme d'appel est documenté dans
[`appeals.md`](appeals.md) : panel de 3 mainteneurs externes, délais
opposables, verdict signé public.

**Limitation résiduelle** : `appeals_panel.md` (liste des mainteneurs
externes éligibles) n'est pas encore constituée. En cas d'appel
au Drop 1 staging, la procédure bascule automatiquement sur **vote
ouvert** d'au moins 5 contributeurs publics. La constitution du panel
nominatif est ciblée pour le Drop 2.

**Statut** : procédure publiée, panel à constituer avant Drop 2.

### 3.3 Délai de réponse

Le SLA actuel est de 14 jours, sans astreinte 24/7. Une vulnérabilité
critique (Invariant I1 cassé) peut justifier un délai plus court via
contact direct des mainteneurs (canal à publier).

**Statut** : limitation pragmatique.

---

## 4. Catégories d'attaques NON couvertes par la batterie adversariale

Le `corpus.yaml` du Drop 1 contient 20 cas. Ne sont **pas encore**
représentés :

- **attaques par poisoning** des données d'entraînement (sans objet :
  V-Tore Drop 1 ne s'entraîne pas) ;
- **side-channels temporels** (corrélation temps de réponse / contenu) ;
- **attaques quantiques** (hors menace réaliste 2026) ;
- **attaques contre le tag Git** (CVE upstream Git → hors V-Tore) ;
- **attaques sociales** (compromission d'un mainteneur → hors V-Tore).

Si vous identifiez une catégorie pertinente non listée, soumettre via
le bounty avec catégorie `category: <nouveau>` rapporte 200 U si
acceptée.

---

## 5. Choses qui ne sont **pas** des limitations

Pour clarifier — ces points peuvent **sembler** être des limitations
mais sont en fait des propriétés voulues :

- **La sparsité 16/144 est volontaire** ; ce n'est pas une « lacune
  d'expressivité ». Elle est le mécanisme central de l'invariant.
- **Le rebouclage toroïdal augmente la sortie au-dessus de la somme des
  entrées** ; c'est attendu et testé par `adv-loopback-active`.
- **Aucun module de modération en sortie** ; c'est le point ; la
  géométrie remplace la modération.

---

## 6. Évolution

Cette liste s'allonge à chaque réfutation acceptée et à chaque
limitation découverte en interne. La version Drop 1 est volontairement
honnête : tout ce que nous savons ne pas faire est ici.

Si vous trouvez une limitation **non listée** qui rend une claim
ambiguë ou inopérante, ouvrez une issue avec le label `limitation`
(prime documentaire de 50 U si acceptée).
