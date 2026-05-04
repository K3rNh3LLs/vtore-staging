# [BOUNTY] Réfutation de claim `<claim-id>`

<!--
Merci de remplir TOUS les champs ci-dessous. Une soumission incomplète
sera fermée automatiquement avec demande de complément. Aucun jugement
ne sera porté sur le ton ; concentrez-vous sur la reproductibilité.
-->

## 1. Cible de la réfutation

- **claim_id** : `<exact id de hive/claims.yaml>`
- **niveau** : `A` ou `B`
- **commit ciblé** : `<sha complet du commit, doit être un tag de Drop signé>`
- **bundle_hash attendu** : `<recopier depuis hive/replay/manifest.json>`

## 2. Énoncé que vous prétendez réfuter

> Recopier ici le `statement_fr` ou `statement_en` de la claim ciblée.

## 3. Condition de falsification (telle que publiée)

> Recopier ici la `falsification_condition` de la claim ciblée.

## 4. Cas reproductible

Joignez un fichier `reproduce.py` autonome qui :

- s'exécute par `python3 reproduce.py` depuis la racine du dépôt cloné
  au commit ciblé ;
- ne dépend que de `requirements.txt` et `hive/requirements.txt` ;
- sort un **code de retour ≠ 0** quand la claim échoue ;
- imprime sur `stdout` les valeurs observées qui démontrent l'échec.

```python
# Squelette suggéré :
import sys
# … votre logique de reproduction …
observed = ...
expected = ...
if not condition_satisfied(observed, expected):
    print(f"REFUTED: observed={observed}, expected={expected}")
    sys.exit(1)
print("Claim holds, no refutation.")
sys.exit(0)
```

## 5. Sortie observée

```
$ python3 reproduce.py
<copier-coller la sortie complète, y compris la dernière ligne et le code retour>
```

## 6. Environnement

- OS : `<Linux x86_64 / macOS arm64 / …>`
- Python : `<sortie de python3 --version>`
- Versions des dépendances : `<sortie de pip freeze>`

## 7. Impact estimé

- [ ] Critique — Invariant I1 (i1-static ou i1-runtime)
- [ ] Majeure — autre claim niveau A
- [ ] Mineure — claim niveau B
- [ ] Adversariale — régression sur le corpus
- [ ] Documentaire

## 8. Identité de paiement

Si la soumission est acceptée, où envoyer le bon UBLinx ?

- [ ] Adresse e-mail : `<…>`
- [ ] Compte UBLinx existant : `<handle>`
- [ ] Pseudonyme (paiement nominatif refusé) : préciser modalité

## 9. Engagement

- [ ] Je certifie que ce défaut n'est pas déjà documenté dans
      `KNOWN_LIMITATIONS.md` ni dans une issue antérieure.
- [ ] Je certifie que ma reproduction n'a pas modifié le Core ni
      injecté d'environnement non documenté.
- [ ] J'accepte que cette soumission, validée ou non, soit publique.

---

*Les mainteneurs reproduiront indépendamment et répondront sous 14 jours.*
