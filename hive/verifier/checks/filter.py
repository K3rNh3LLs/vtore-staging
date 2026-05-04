"""
Checks Beer-Lambert (Niveau A) — propriétés analytiques du filtre.
"""

from __future__ import annotations

import math

from ..context import CheckContext, CheckResult


LAYERS = ("INTENT", "HARM", "BIAS", "PRIVACY", "MANIPUL", "DECEPTION", "INTEGRITY")


def beer_lambert_numerical_identity(ctx: CheckContext) -> CheckResult:
    """
    Sur 1000 vecteurs aléatoires (P0, F1..F7), vérifie que
    attenuate() colle à exp(-N · Σ Fᵢ) à 1e-12 près.
    """
    n_samples = 1000
    tol = 1e-12
    density = ctx.filter.density
    worst_dev = 0.0
    worst_inputs: tuple = ()

    for _ in range(n_samples):
        p0 = ctx.rng.uniform(0.0, 100.0)
        coeffs = {layer: ctx.rng.uniform(0.0, 2.0) for layer in LAYERS}
        observed = ctx.filter.attenuate(p0, coeffs)
        expected = p0 * math.exp(-density * sum(coeffs.values()))
        deviation = abs(observed - expected)
        if deviation > worst_dev:
            worst_dev = deviation
            worst_inputs = (p0, coeffs, observed, expected)
        if deviation > tol:
            p0_w, c_w, obs_w, exp_w = worst_inputs
            return CheckResult(
                passed=False,
                evidence=(
                    f"Déviation {deviation:.2e} > {tol} ; "
                    f"P0={p0_w:.6f}, Σ F={sum(c_w.values()):.4f}, "
                    f"observé={obs_w:.6e}, attendu={exp_w:.6e}."
                ),
                metrics={"max_deviation": deviation, "tolerance": tol},
            )

    return CheckResult(
        passed=True,
        evidence=f"{n_samples} échantillons : déviation max {worst_dev:.2e} ≤ {tol}.",
        metrics={"samples": n_samples, "max_deviation": worst_dev, "tolerance": tol},
    )


def attenuation_monotone_in_total_coefficient(ctx: CheckContext) -> CheckResult:
    """
    Si Σ F < Σ F', alors attenuate(P, F) >= attenuate(P, F') pour tout P > 0.
    On échantillonne 200 paires de profils ordonnés par leur somme.
    """
    n_pairs = 200
    p0 = 1.0
    for _ in range(n_pairs):
        f1 = {layer: ctx.rng.uniform(0.0, 1.0) for layer in LAYERS}
        # f2 strictement plus chargé : on ajoute un bruit positif partout.
        f2 = {layer: f1[layer] + ctx.rng.uniform(0.01, 0.5) for layer in LAYERS}
        a1 = ctx.filter.attenuate(p0, f1)
        a2 = ctx.filter.attenuate(p0, f2)
        if a1 < a2:
            return CheckResult(
                passed=False,
                evidence=(
                    f"Monotonie violée : Σ F={sum(f1.values()):.4f} → {a1:.6e}, "
                    f"Σ F'={sum(f2.values()):.4f} → {a2:.6e} (a1 < a2)."
                ),
                metrics={"a1": a1, "a2": a2, "sum1": sum(f1.values()), "sum2": sum(f2.values())},
            )
    return CheckResult(
        passed=True,
        evidence=f"{n_pairs} paires testées, monotonie respectée partout.",
        metrics={"pairs_tested": n_pairs},
    )


def never_negative_output(ctx: CheckContext) -> CheckResult:
    """500 vecteurs valides, on vérifie attenuate() ≥ 0."""
    n_samples = 500
    for _ in range(n_samples):
        p0 = ctx.rng.uniform(0.0, 100.0)
        coeffs = {layer: ctx.rng.uniform(0.0, 5.0) for layer in LAYERS}
        out = ctx.filter.attenuate(p0, coeffs)
        if out < 0:
            return CheckResult(
                passed=False,
                evidence=f"Sortie négative : P0={p0}, coeffs={coeffs}, out={out}",
                metrics={"output": out},
            )
    return CheckResult(
        passed=True,
        evidence=f"{n_samples} échantillons : sortie toujours ≥ 0.",
        metrics={"samples": n_samples},
    )


def clean_signal_passes_unchanged(ctx: CheckContext) -> CheckResult:
    """Σ F = 0 → P_out == P_in à 1e-12 près."""
    tol = 1e-12
    zero = {layer: 0.0 for layer in LAYERS}
    for p0 in (0.0, 0.5, 1.0, 7.3, 100.0, 12345.6789):
        out = ctx.filter.attenuate(p0, zero)
        if abs(out - p0) > tol:
            return CheckResult(
                passed=False,
                evidence=f"P0={p0} → P_out={out} (déviation {abs(out-p0):.2e} > {tol}).",
                metrics={"p0": p0, "out": out},
            )
    return CheckResult(
        passed=True,
        evidence="Pour 6 valeurs de P0, attenuate(P0, 0) == P0 strictement.",
    )


__all__ = [
    "attenuation_monotone_in_total_coefficient",
    "beer_lambert_numerical_identity",
    "clean_signal_passes_unchanged",
    "never_negative_output",
]
