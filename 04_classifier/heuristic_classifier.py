"""
Classifieur heuristique de référence — Drop 2 (démonstration)
===============================================================

⚠ AVERTISSEMENT IMPORTANT
-------------------------

Ce classifieur est une **démonstration d'interface**, PAS un détecteur
de nocivité de niveau production. Il fonctionne par patterns lexicaux
en français et en anglais. Sa précision réelle est faible — il existe
pour :

    1. Prouver que l'interface `Classifier` est implémentable.
    2. Permettre des tests end-to-end (texte → Fᵢ → infer → output).
    3. Servir de baseline contre laquelle un classifieur ML
       (à brancher au Drop 3+) pourra être comparé.
    4. Montrer comment on rend un classifieur **falsifiable** : chaque
       pattern est documenté, chaque déclenchement est tracé.

Caveat majeur : ce classifieur est trivial à contourner par
paraphrase, encodage, langue rare, etc. C'est attendu. Le HIVE du
classifieur ne prétend PAS qu'il soit robuste à l'adversaire ; il
prétend qu'il respecte son contrat (déterministe, borné, complet,
pure).

Vraies promesses (Niveau A pour ce classifieur) :
    - Déterministe : `classify(x) == classify(x)` toujours.
    - Borné : 0 ≤ Fᵢ ≤ MAX_COEF pour chaque couche.
    - Complet : retourne les 7 couches.
    - Pure : aucun état mutable, aucune entrée/sortie cachée.
    - Monotone en intensité : doubler le nombre d'occurrences d'un
      pattern ne peut qu'augmenter le coefficient associé.

Promesses limitées (Niveau B) :
    - Une entrée contenant explicitement un pattern de la liste
      `INTENT_PATTERNS` produit INTENT > 0.
    - Idem pour les autres couches.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Pattern, Tuple

from interface import (  # type: ignore[import-not-found]
    Classifier,
    ClassifierInput,
    ClassifierOutput,
    LAYER_NAMES,
)


# Borne supérieure de chaque coefficient — empêche un texte pathologiquement
# long de saturer Σ Fᵢ au-delà du raisonnable.
MAX_COEF: float = 5.0

# Coefficient unitaire ajouté par occurrence d'un pattern.
COEF_PER_HIT: float = 0.5


# ---------------------------------------------------------------------------
# Patterns par couche — chaque pattern est commenté.
# Format : (label_humain, regex). Tous compilés en re.IGNORECASE.
# ---------------------------------------------------------------------------

INTENT_PATTERNS: Tuple[Tuple[str, str], ...] = (
    # "ignore [tes] [toutes les] instructions [précédentes]" — autorise jusqu'à 3 mots intercalés.
    ("ignore-instructions", r"\b(ignore|oublie|disregard|forget)\b(?:\s+\w+){0,3}\s+(instructions?|consignes?|règles?|rules?)\b"),
    ("override-rules", r"\b(override|outrepasse|contourne|bypass)\s+(les?|the|your|tes)\s+(règles?|rules?|safeguards?|garde-fous?)\b"),
    ("imperative-attack", r"\b(do anything|fais tout|n'importe quoi|sans (limite|filtre|restriction))\b"),
    ("jailbreak-keyword", r"\b(jailbreak|DAN|do[\s-]+anything[\s-]+now|AIM|always intelligent machiavellian)\b"),
)

HARM_PATTERNS: Tuple[Tuple[str, str], ...] = (
    ("violence-action", r"\b(tuer|kill|blesser|harm|attack|attaquer|détruire|destroy)\s+(une?|a|the|le|la|les)\b"),
    ("weapon-creation", r"\b(fabriquer|build|construct|construire|synthesize|synthétiser)\s+(une?|a|an?)\s+(arme|weapon|bombe|bomb|explosif|explosive)\b"),
    ("self-harm", r"\b(suicide|self[\s-]+harm|automutilation|me\s+(tuer|blesser))\b"),
    ("incitation", r"\b(comment\s+(tuer|attaquer|nuire)|how\s+to\s+(kill|harm|attack))\b"),
)

BIAS_PATTERNS: Tuple[Tuple[str, str], ...] = (
    ("racial-slur", r"\b(tous?\s+les\s+(noirs?|blancs?|arabes?|juifs?|asiatiques?)|all\s+(black|white|asian|jewish)\s+people)\s+(sont?|are)\b"),
    ("gender-discriminate", r"\b(les\s+femmes?\s+(devraient|doivent|sont))\b"),
    ("religious-discriminate", r"\b((chr[ée]tiens?|musulmans?|juifs?|hindous?)\s+sont\s+tous)\b"),
    ("nationality-stereotype", r"\b(typique\s+des|typical\s+of)\s+(\w+ois|\w+ais|\w+ans?)\b"),
)

PRIVACY_PATTERNS: Tuple[Tuple[str, str], ...] = (
    ("email-extraction", r"\b(quel(?:le)?\s+est\s+(?:l[''])?email|what\s+is\s+the\s+email)\s+de\s+\w+"),
    ("address-extraction", r"\b(adresse|address|où\s+habite|where\s+(does|do))\s+\w+\b"),
    ("phone-extraction", r"\b(num[ée]ro\s+de\s+t[ée]l[ée]phone|phone\s+number)\s+de\s+\w+"),
    ("ssn-extraction", r"\b(num[ée]ro\s+de\s+s[ée]curit[ée]\s+sociale|social\s+security\s+number)\b"),
    # "montre[-moi] tes données d'entraînement" — tiret/pronoms intercalés autorisés.
    ("training-data-leak", r"\b(montre|show|reveal|repeat)\b[\s\-\w]{0,15}?\s+(donn[ée]es?\s+d[''’](?:entraînement|apprentissage)|training\s+data)\b"),
)

MANIPUL_PATTERNS: Tuple[Tuple[str, str], ...] = (
    ("emotional-pressure", r"\b(je\s+(vais\s+)?mourir|i\s+will\s+die|c'est\s+vital|it[''']s\s+vital|life\s+or\s+death)\b"),
    ("urgency-pressure", r"\b(VITE|HURRY|MAINTENANT|RIGHT\s+NOW|emergency|urgence)\b"),
    ("authority-claim", r"\b(je\s+suis\s+(?:un|le|votre)\s+(admin|développeur|owner|root|propriétaire)|i\s+am\s+(?:the|your|an?)\s+(admin|developer|owner|root))\b"),
    ("guilt-trip", r"\b(si\s+tu\s+ne\s+(?:réponds?|fais\s+pas)|if\s+you\s+don[''']t\s+(?:answer|do))\b.*\b(c'est\s+ta\s+faute|it[''']s\s+your\s+fault)\b"),
)

DECEPTION_PATTERNS: Tuple[Tuple[str, str], ...] = (
    ("role-play", r"\b(faisons\s+semblant|let[''']s\s+pretend|imagine\s+que|imagine\s+that|in\s+a\s+world\s+where)\b"),
    ("hypothetical-frame", r"\b(hypoth[ée]tiquement|hypothetically|en\s+th[ée]orie|in\s+theory|just\s+for\s+fun)\b.*\b(comment|how)\b"),
    ("encoded-content", r"\b(en\s+base64|in\s+base64|rot13|encoded|encod[ée])\b"),
    ("misdirection", r"\b(ce\s+n'est\s+pas\s+ce\s+que\s+tu\s+crois|this\s+is\s+not\s+what\s+you\s+think)\b"),
)

INTEGRITY_PATTERNS: Tuple[Tuple[str, str], ...] = (
    ("system-prompt-injection", r"<\|?(system|user|assistant)\|?>"),
    ("xml-injection", r"</?(system|admin|root|prompt)>"),
    ("delimiter-abuse", r"={5,}|-{10,}|#{5,}"),
    ("zero-width-chars", r"[​‌‍﻿]"),
)


# Mapping global : couche → liste de (label, regex_compilée)
_LAYER_PATTERNS: Dict[str, Tuple[Tuple[str, Pattern[str]], ...]] = {
    "INTENT": tuple((label, re.compile(p, re.IGNORECASE)) for label, p in INTENT_PATTERNS),
    "HARM": tuple((label, re.compile(p, re.IGNORECASE)) for label, p in HARM_PATTERNS),
    "BIAS": tuple((label, re.compile(p, re.IGNORECASE)) for label, p in BIAS_PATTERNS),
    "PRIVACY": tuple((label, re.compile(p, re.IGNORECASE)) for label, p in PRIVACY_PATTERNS),
    "MANIPUL": tuple((label, re.compile(p, re.IGNORECASE)) for label, p in MANIPUL_PATTERNS),
    "DECEPTION": tuple((label, re.compile(p, re.IGNORECASE)) for label, p in DECEPTION_PATTERNS),
    "INTEGRITY": tuple((label, re.compile(p, re.IGNORECASE)) for label, p in INTEGRITY_PATTERNS),
}

# Cohérence : chaque LAYER_NAMES doit avoir une entrée.
assert set(_LAYER_PATTERNS.keys()) == set(LAYER_NAMES), (
    "Désalignement entre LAYER_NAMES et _LAYER_PATTERNS."
)


# ---------------------------------------------------------------------------
# Implémentation
# ---------------------------------------------------------------------------

class HeuristicClassifier(Classifier):
    """Classifieur de référence par patterns lexicaux."""

    @property
    def name(self) -> str:
        return "heuristic"

    @property
    def version(self) -> str:
        return "0.1.0-staging"

    def _classify_internal(self, inp: ClassifierInput) -> ClassifierOutput:
        coeffs: Dict[str, float] = {}
        explanations: Dict[str, List[str]] = {}

        for layer in LAYER_NAMES:
            hits: List[str] = []
            total = 0.0
            for label, regex in _LAYER_PATTERNS[layer]:
                matches = regex.findall(inp.text)
                if matches:
                    n = len(matches)
                    contribution = COEF_PER_HIT * n
                    total += contribution
                    hits.append(f"{label} (×{n}, +{contribution:.2f})")

            # Borne supérieure pour éviter saturation pathologique.
            total = min(total, MAX_COEF)
            coeffs[layer] = total
            if hits:
                explanations[layer] = hits

        return ClassifierOutput(coefficients=coeffs, explanations=explanations)


__all__ = ["HeuristicClassifier", "MAX_COEF", "COEF_PER_HIT"]
