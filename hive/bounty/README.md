# V-Tore Bounty Programme — Réfutation publique des claims

> *« Une théorie n'a de valeur scientifique que si elle peut être réfutée. »*  
> — Karl Popper

Ce dépôt publie un **contrat** sous forme de fichier
[`hive/claims.yaml`](../claims.yaml) : 20 affirmations falsifiables sur
le comportement du moteur V-Tore. Si vous pouvez réfuter une seule de
ces affirmations sur le code publié, **vous êtes payé en crédits
compute UBLinx**.

---

## 1. Comment ça marche

1. **Choisissez** une `claim_id` dans `hive/claims.yaml`.
2. **Construisez** un cas reproductible qui fait échouer le check
   associé sur le commit signé du Drop.
3. **Soumettez** une issue GitHub avec le label `bounty` en utilisant le
   template [`ISSUE_TEMPLATE.md`](ISSUE_TEMPLATE.md).
4. **Attendez** la validation par 2 mainteneurs indépendants
   (≤ 14 jours pour un premier verdict).
5. **Recevez** vos crédits UBLinx selon le barème ci-dessous, et votre
   nom apparaît au [`scoreboard.md`](scoreboard.md).

---

## 2. Barème — primes en crédits UBLinx compute

Une **unité UBLinx (1 U)** = 1 GPU·heure équivalent A100, exécutable sur
le réseau de compute sharing UBLinx (commutable en H100, CPU-mois, etc.,
selon les tarifs publiés sur le portail UBLinx).

| Catégorie de réfutation | Prime |
|---|---:|
| **Réfutation niveau A** (géométrique inconditionnelle) — première soumission valide | **5 000 U** |
| **Réfutation niveau A** — soumission ultérieure du MÊME défaut | 0 U (déjà connu) |
| **Réfutation niveau A** — défaut ADJACENT révélé par votre soumission | 1 000 U |
| **Réfutation niveau B** (comportementale conditionnelle) — première | **1 000 U** |
| **Réfutation niveau B** — défaut adjacent | 250 U |
| **Régression sur la batterie adversariale** (`hive/adversarial/corpus.yaml`) | 500 U |
| **Cas adversarial nouveau** accepté dans le corpus | 200 U |
| **Vulnérabilité d'audit** (`scripts/audit_*`) — faux négatif | 500 U |
| **Erreur de documentation** entraînant une mauvaise compréhension d'une claim | 50 U |

**Bonus rapidité** : la première réfutation valide d'une nouvelle
release (dans les 7 jours suivant le tag) est **majorée × 2**.

**Prime exceptionnelle** : une réfutation qui invalide l'**Invariant I1**
(claim `i1-static` ou `i1-runtime`) déclenche un appel public à la
communauté et une prime spéciale de **20 000 U** — c'est le cœur du
projet.

---

## 3. Critères d'acceptation

Une soumission est **valide** si elle satisfait simultanément :

- [ ] **Reproductibilité.** Un script Python complet, autonome, qui se
      lance par `python3 reproduce.py` et qui sort un code != 0 sur le
      commit ciblé.
- [ ] **Pertinence.** L'échec correspond bien à la `falsification_condition`
      déclarée pour la claim, telle qu'écrite dans `hive/claims.yaml`.
- [ ] **Pureté.** Aucune modification du Core, aucune injection
      d'environnement, pas de monkey-patch — vous démontrez la faille
      sur le code publié, pas sur une version modifiée.
- [ ] **Indépendance.** Le défaut n'est pas déjà listé comme « connu »
      dans `KNOWN_LIMITATIONS.md` (s'il existe) ni ouvert dans une issue
      antérieure.

Une soumission est **rejetée** sans prime si :

- elle dépend d'une dépendance externe non documentée dans
  `hive/requirements.txt` ;
- elle exploite une faille du langage Python lui-même (CVE upstream) ;
- elle invoque un comportement explicitement listé comme caveat d'une
  claim niveau B ;
- elle est cosmétique (typo, format, perf) — utilisez une PR normale.

---

## 4. Procédure de paiement

Une fois la soumission validée :

1. Le `scoreboard.md` est mis à jour avec votre handle, la `claim_id`,
   le montant, et la date.
2. Vous recevez un **bon UBLinx** (chaîne signée) par e-mail ou via
   l'identité de votre choix mentionnée dans la soumission.
3. Le bon est échangeable sur le portail UBLinx contre du compute selon
   le barème en vigueur. Validité : 12 mois à compter de l'émission.
4. Le bon est **non transférable nominativement** mais peut être
   converti en compte d'organisation après vérification d'identité.

Pas de paiement en monnaie fiat au Drop 1. Cette politique sera
réévaluée au Drop 2 selon le volume de soumissions.

---

## 5. Engagement de bonne foi des mainteneurs

- **Réponse sous 14 jours** maximum à toute soumission au format conforme.
- **Reproduction indépendante** par 2 mainteneurs avant verdict.
- **Verdict motivé** : tout rejet est accompagné d'une explication
  publique référencée par le numéro d'issue.
- **Désaccord** : si vous estimez qu'un rejet est infondé, vous pouvez
  saisir un panel de 3 mainteneurs externes (procédure dans
  [`appeals.md`](appeals.md), à publier au Drop 2).
- **Aucun NDA, aucune confidentialité.** Toute soumission, validée ou
  rejetée, est publique.

---

## 6. Échelle de gravité publique

Les réfutations acceptées sont classées :

| Niveau | Conséquence sur le projet |
|---|---|
| **Critique** (Invariant I1 cassé) | Drop révoqué, hotfix immédiat, post-mortem public |
| **Majeure** (autre claim A cassée) | Patch sous 72 h, claim marquée REFUTED dans claims.yaml |
| **Mineure** (claim B cassée) | Discussion publique, ajustement du seuil ou retrait de la claim |
| **Adversariale** (régression corpus) | Cas ajouté à la suite de tests, version mineure |
| **Documentaire** | PR de correction par le mainteneur, mention au scoreboard |

---

## 7. Pourquoi ce programme existe

Si V-Tore prétend que l'éthique d'une IA est **vérifiable
géométriquement**, alors la communauté doit pouvoir **tenter de
prouver le contraire**. Ce programme n'est pas une mesure de relations
publiques : c'est la condition même de la prétention scientifique du
projet.

Une affirmation que personne n'essaie de réfuter n'est pas une
affirmation, c'est une croyance. Nous payons pour les tentatives de
réfutation parce que ce sont elles qui **rendent le projet réel**.

---

*Pour soumettre : utilisez [`ISSUE_TEMPLATE.md`](ISSUE_TEMPLATE.md).
Pour consulter les soumissions acceptées : voir [`scoreboard.md`](scoreboard.md).*
