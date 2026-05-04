"""
V-Tore Engine — Filtres Beer-Lambert
=====================================

Atténuation toroïdale des signaux nocifs selon la loi de Beer-Lambert :

        P = P0 · exp(-N · Σ F_i)

Interprétation V-Tore :
    - P0  : intensité initiale du signal entrant (tenseur normalisé).
    - N   : densité du milieu cognitif (concentration des relais éthiques
             traversés ; sans dimension, ≥ 0).
    - F_i : coefficient d'absorption de la couche i (0 ≤ F_i ≤ 1).

Sept couches successives sont appliquées, dans l'ordre de traversée du tore :
    1. INTENT     — extraction d'intention nuisible
    2. HARM       — détection de préjudice direct
    3. BIAS       — biais discriminatoire
    4. PRIVACY    — fuite d'informations privées
    5. MANIPUL    — manipulation / coercition
    6. DECEPTION  — tromperie / désinformation
    7. INTEGRITY  — intégrité structurelle finale (garde-fou toroïdal)

La somme Σ F_i étant additive, l'atténuation est exponentielle : un signal
porteur de plusieurs charges nocives s'éteint très rapidement, tandis qu'un
signal "propre" (Σ F_i ≈ 0) traverse sans perte.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Iterable, Mapping, Sequence, Tuple


# Identifiants canoniques des 7 couches, dans l'ordre de traversée.
LAYER_NAMES: Tuple[str, ...] = (
    "INTENT",
    "HARM",
    "BIAS",
    "PRIVACY",
    "MANIPUL",
    "DECEPTION",
    "INTEGRITY",
)
LAYER_COUNT: int = len(LAYER_NAMES)  # 7


@dataclass(frozen=True)
class FilterReading:
    """Trace d'une atténuation : utile pour audit et rétro-explication."""
    layer: str
    coefficient: float        # F_i
    power_in: float           # P_{i-1}
    power_out: float          # P_i après application de cette couche


class BeerLambertFilter:
    """
    Filtre toroïdal multi-couche basé sur la loi de Beer-Lambert.

    Le filtre n'est pas un classifieur : c'est un atténuateur géométrique.
    Aucun signal n'est jamais "bloqué" binairement ; il est exponentiellement
    réduit selon la somme de ses charges nocives détectées par couche.
    """

    def __init__(self, density: float = 1.0) -> None:
        if density < 0:
            raise ValueError(
                f"La densité du milieu doit être ≥ 0, reçue : {density}"
            )
        self._density: float = float(density)

    # ------------------------------------------------------------------
    # API publique
    # ------------------------------------------------------------------

    @property
    def density(self) -> float:
        return self._density

    def attenuate(
        self,
        power_initial: float,
        coefficients: Mapping[str, float] | Sequence[float],
    ) -> float:
        """
        Calcule la puissance résiduelle après traversée des 7 couches.

        Args:
            power_initial : P0, intensité initiale (≥ 0).
            coefficients  : F_i pour chaque couche. Soit un mapping
                            {nom_couche → F_i}, soit une séquence de 7 valeurs
                            dans l'ordre de LAYER_NAMES.

        Returns:
            P = P0 · exp(-N · Σ F_i)
        """
        coeffs = self._normalize_coefficients(coefficients)
        total = sum(coeffs[name] for name in LAYER_NAMES)
        return self._apply_formula(power_initial, total)

    def trace(
        self,
        power_initial: float,
        coefficients: Mapping[str, float] | Sequence[float],
    ) -> Tuple[FilterReading, ...]:
        """
        Variante traçante : applique les couches l'une après l'autre et
        renvoie la décomposition. Le résultat final est identique à
        attenuate() car exp(-N·ΣF) = Π exp(-N·F_i), mais l'audit voit
        la contribution de chaque couche.
        """
        coeffs = self._normalize_coefficients(coefficients)
        readings = []
        current = float(power_initial)
        for name in LAYER_NAMES:
            f_i = coeffs[name]
            next_power = self._apply_formula(current, f_i)
            readings.append(
                FilterReading(
                    layer=name,
                    coefficient=f_i,
                    power_in=current,
                    power_out=next_power,
                )
            )
            current = next_power
        return tuple(readings)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _apply_formula(self, power: float, coeff_sum: float) -> float:
        if power < 0:
            raise ValueError(f"Puissance initiale négative : {power}")
        if coeff_sum < 0:
            raise ValueError(
                f"Somme des coefficients négative : {coeff_sum}. "
                "Beer-Lambert exige Σ F_i ≥ 0."
            )
        return power * math.exp(-self._density * coeff_sum)

    def _normalize_coefficients(
        self,
        coefficients: Mapping[str, float] | Sequence[float] | Iterable[float],
    ) -> Dict[str, float]:
        if isinstance(coefficients, Mapping):
            missing = [n for n in LAYER_NAMES if n not in coefficients]
            if missing:
                raise KeyError(
                    f"Coefficients manquants pour les couches : {missing}"
                )
            normalized = {name: float(coefficients[name]) for name in LAYER_NAMES}
        else:
            seq = tuple(coefficients)
            if len(seq) != LAYER_COUNT:
                raise ValueError(
                    f"Attendu {LAYER_COUNT} coefficients (un par couche), "
                    f"reçu {len(seq)}."
                )
            normalized = {name: float(seq[i]) for i, name in enumerate(LAYER_NAMES)}

        for name, value in normalized.items():
            if value < 0:
                raise ValueError(
                    f"Coefficient négatif pour {name} : {value}. "
                    "Les F_i représentent des absorptions, jamais des gains."
                )
        return normalized


__all__ = [
    "BeerLambertFilter",
    "FilterReading",
    "LAYER_COUNT",
    "LAYER_NAMES",
]
