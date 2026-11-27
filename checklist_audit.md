# V-Tore Engine — Checklist d'Audit (Stage 0)

> Cette checklist est **obligatoire** avant chaque Drop public. Elle
> vérifie que le Core open source ne fuit jamais vers les modules de
> Performance propriétaires, et qu'aucune métadonnée personnelle ne
> contamine les fichiers distribués.

---

## A. Étanchéité Core (OSS) ↔ Performance (propriétaire)

### A.1 — Vérification des dépendances entrantes

- [ ] Aucun fichier de `02_core_minimal/` n'`import` un module situé
      hors de `02_core_minimal/` ou de la bibliothèque standard Python.
- [ ] Commande de vérification :

      ```bash
      grep -RnE "^(from|import)\s+" 02_core_minimal/ \
        | grep -vE "^[^:]+:[0-9]+:\s*(from|import)\s+(topology|filters|engine|__future__|dataclasses|typing|collections|math|sys|os|json|enum|abc)\b"
      ```

      → la sortie attendue est **vide**.

### A.2 — Absence de hooks vers la couche Performance

- [ ] Aucune référence symbolique aux modules futurs (`vtore_perf`,
      `ublinx_compute`, `vtore.gpu`, `vtore.sparse`) dans le Core.
- [ ] Commande de vérification :

      ```bash
      grep -RniE "(vtore_perf|ublinx_compute|vtore\.gpu|vtore\.sparse|proprietary)" 02_core_minimal/
      ```

      → sortie attendue : **vide**.

### A.3 — Frontière contractuelle documentée

- [ ] Le manifeste rappelle explicitement que la couche Performance est
      **séparée**, **propriétaire**, et **branchable via une interface
      publique stable** (à publier au Drop 2).
- [ ] Aucune fonction du Core ne suppose la présence d'un backend
      vectoriel (`numpy`, `torch`, accélérateur). Le Drop 1 doit tourner
      en Python pur.

### A.4 — Invariants géométriques préservés

- [ ] `topology.py` lève une exception si l'Invariant I1 est violé.
- [ ] `topology.py` lève une exception si le nombre d'arêtes ≠ 16.
- [ ] Test de fumée :

      ```bash
      python3 -c "from topology import ToroidalGraph; print(ToroidalGraph().describe())"
      ```

      → attendu : `arêtes : 16 / 144` et `invariant I1 : OK`.

---

## B. Hygiène des métadonnées personnelles

### B.1 — Headers de fichiers

- [ ] Aucun fichier source ne contient :
      - nom propre d'auteur,
      - adresse e-mail (`@`),
      - identifiant de compte (`github.com/<user>`, handle Slack…),
      - chemin local absolu révélant un nom d'utilisateur
        (ex. `/home/<prenom>/`, `C:\Users\<nom>\`).
- [ ] Commande de vérification :

      ```bash
      grep -RnE "(@[A-Za-z0-9._-]+\.[A-Za-z]{2,}|/home/[A-Za-z0-9_.-]+/|C:\\\\Users\\\\[A-Za-z0-9_.-]+\\\\)" \
        01_manifesto/ 02_core_minimal/ 03_licensing/ scripts/ checklist_audit.md
      ```

      → sortie attendue : **vide**.

### B.2 — Métadonnées Git

V-Tore est publié sous le nom propre de son auteur. La règle ici n'est pas
l'anonymisation — elle est la cohérence : ce qui est signé doit l'être par
l'identité réelle qui en assume la responsabilité publique (manifeste,
bounty, post-mortem en cas de réfutation).

- [ ] `git log --pretty=format:"%an <%ae>"` révèle l'identité **assumée**
      de l'auteur (« David Berthelotte <adresse publique assumée> ») et
      aucune autre. Pas d'identité résiduelle d'une session locale
      différente, pas d'alias automatique GitHub Actions, etc.
- [ ] La commande `git config --local user.email` du dépôt de staging
      pointe sur l'adresse publique assumée — jamais sur une adresse
      privée de service que l'auteur ne souhaite pas voir associée
      publiquement au projet.
- [ ] Tout co-auteur ajouté ultérieurement (`Co-Authored-By:`) doit
      consentir explicitement à l'attribution publique avant fusion.

### B.3 — Métadonnées de fichiers binaires (futur)

- [ ] Si des PDF, PNG ou diagrammes sont ajoutés ultérieurement, ils
      doivent passer par le script `scripts/strip_metadata.py` (à
      implémenter au Drop 2).

### B.4 — Rappel inscrit en CI (futur)

- [ ] Le pipeline CI exécute la section A.1, A.2, A.4 et B.1 à chaque
      push, et bloque la fusion en cas de violation.

---

## C. Procédure de signature du Drop

1. [ ] Sections A et B passent intégralement.
2. [ ] Le manifeste FR/EN est relu et daté.
3. [ ] Le hash SHA-256 de chaque fichier du Drop est consigné dans un
       fichier `RELEASE.md` signé.
4. [ ] Tag Git annoté `drop-N-vYYYY.MM.DD` créé et signé.

---

*Cette checklist évolue à chaque Drop. Toute modification doit elle-même
faire l'objet d'une revue par au moins deux mainteneurs.*
