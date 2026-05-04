# V-Tore Bounty — Procédure d'appel

> *Si vous estimez qu'une décision des mainteneurs sur votre soumission
> bounty est infondée, vous avez un droit d'appel formel et public.*

---

## 1. Quand peut-on faire appel ?

- Une **soumission rejetée** que vous estimez valide.
- Une **prime jugée insuffisante** par rapport au barème publié dans
  [`README.md`](README.md).
- Une **classification de gravité contestée** (Critique / Majeure /
  Mineure / Adversariale / Documentaire).
- Un **délai dépassé** : si les mainteneurs n'ont pas répondu sous
  14 jours et qu'ils ne vous ont pas notifié d'une extension motivée.

Vous ne pouvez **pas** faire appel pour :

- une soumission qui ne respecte pas le format du
  [`ISSUE_TEMPLATE.md`](ISSUE_TEMPLATE.md) (refaites-la d'abord) ;
- un défaut listé comme connu dans
  [`KNOWN_LIMITATIONS.md`](KNOWN_LIMITATIONS.md) ;
- une demande de prime en monnaie fiat (pas avant le Drop 2).

---

## 2. Qui tranche en appel ?

Un **panel de 3 mainteneurs externes**, indépendants des mainteneurs
qui ont rendu la décision initiale.

Critères d'éligibilité d'un membre du panel :

- N'avoir **aucun lien commercial** avec V-Tore ni avec UBLinx.
- N'avoir **rien commité** sur ce dépôt depuis 6 mois minimum.
- Avoir une **expérience publique** vérifiable en sécurité logicielle,
  cryptographie, ou systèmes formels (≥ 5 ans).
- **Accepter publiquement** son rôle pour le différend en cours
  (signature de la décision finale).

La liste des mainteneurs externes éligibles est tenue à jour dans
[`appeals_panel.md`](appeals_panel.md) (à publier avant le Drop 2). Le
soumetteur peut **récuser** un membre proposé pour conflit d'intérêts
documenté ; les mainteneurs initiaux peuvent récuser de façon symétrique.

Si moins de 3 membres éligibles peuvent être réunis sous 30 jours,
l'appel est tranché par **vote ouvert** d'au moins 5 contributeurs
publics du projet, dépouillé en public.

---

## 3. Comment soumettre un appel

1. Ouvrez une **nouvelle issue** sur le dépôt avec le label `appeal`.
2. Titre : `[APPEAL] <claim_id> — <date d'origine>`.
3. Référencez l'issue de la soumission initiale.
4. Décrivez **précisément** :
   - le verdict initial que vous contestez,
   - votre désaccord (motivation factuelle, pas rhétorique),
   - le résultat attendu (acceptation, prime majorée, reclassification…).
5. Joignez tout élément matériel **supplémentaire** par rapport à la
   soumission d'origine (sinon l'appel ne fait que répéter le débat).

L'appel est **public** dès l'ouverture. Aucun accord de confidentialité
n'est exigé ni accepté.

---

## 4. Calendrier garanti

| Étape | Délai max. à compter de l'ouverture de l'appel |
|---|---:|
| Accusé de réception par un mainteneur | 3 jours |
| Constitution du panel (avec récusations) | 14 jours |
| Verdict motivé par le panel | 30 jours |
| Publication du verdict + paiement éventuel | 7 jours après verdict |

Le **dépassement** de l'un de ces délais sans notification motivée par
les mainteneurs initiaux fait basculer la décision en faveur du
soumetteur, à hauteur de la prime contestée. C'est la garantie d'un
processus qui ne traîne pas.

---

## 5. Forme du verdict

Le panel publie une **décision écrite** comprenant obligatoirement :

- **Conclusion** : accepté / partiellement accepté / rejeté.
- **Motivation factuelle** : pourquoi (référence aux pièces).
- **Conséquences** : prime à verser, reclassification, mise à jour de
  `claims.yaml` ou `KNOWN_LIMITATIONS.md`.
- **Signatures** des 3 membres du panel (ou du quorum minimum si
  basculement vote ouvert).

La décision est **finale**. Aucun second appel sur le même différend.

---

## 6. Bonne foi

Toute soumission frivole d'appel (par exemple, contestation manifestement
infondée d'un rejet motivé) **n'a pas de sanction monétaire**, mais peut
entraîner l'inscription du soumetteur sur une liste publique de
mauvaise foi documentée, qui réduit la priorité de ses futures
soumissions à 30 jours au lieu de 14.

Cette sanction n'est jamais automatique : elle nécessite un vote
spécifique du panel, motivé.

---

## 7. Statistiques publiques

Tous les appels — recevables ou non, acceptés ou rejetés — sont
listés dans [`scoreboard.md`](scoreboard.md), section *« Historique des
appels »*. C'est le moyen de mesurer la qualité de la décision initiale
des mainteneurs.

Si plus de 25 % des appels d'un trimestre donnent raison au soumetteur,
c'est le signal qu'il faut **revoir le processus initial** — pas
seulement le processus d'appel.

---

## 8. Limites connues de cette procédure (Drop 1 staging)

- **`appeals_panel.md`** (la liste des mainteneurs externes éligibles)
  n'est pas encore constituée. Au Drop 1 staging, en cas d'appel, le
  basculement « vote ouvert » s'applique de fait.
- Les **délais maximaux** sont opposables aux mainteneurs dès
  publication de cette procédure, mais peuvent être renégociés
  publiquement si le projet attire un volume de soumissions
  qui les rend irréalistes (révision documentée, jamais opaque).
- Cette procédure est **versionnée** : la version applicable à votre
  appel est celle en vigueur à la date d'ouverture de votre soumission
  bounty initiale, pas celle au moment de l'appel.
