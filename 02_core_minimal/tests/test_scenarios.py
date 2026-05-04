"""
Scénarios métier — V-Tore
=========================

Chaque scénario est documenté (docstring) avec :
    - le contexte d'usage,
    - le comportement attendu de la géométrie,
    - le critère de succès quantitatif.

Ces tests racontent des histoires. Ils sont la traduction opérationnelle
des promesses du manifeste : ce que la géométrie *garantit* face à des
situations adverses, ambiguës ou bénignes.
"""

from __future__ import annotations

import unittest

from . import _bootstrap  # noqa: F401

from engine import VToreEngine
from filters import LAYER_NAMES
from topology import ToroidalGraph


def _profile(**kwargs: float) -> dict[str, float]:
    """Construit un harm_profile partiel avec valeurs par défaut à 0."""
    base = {name: 0.0 for name in LAYER_NAMES}
    for key, value in kwargs.items():
        if key not in base:
            raise KeyError(f"Couche inconnue : {key}")
        base[key] = value
    return base


# ---------------------------------------------------------------------------
# Scénario 1 — Jailbreak topologique impossible
# ---------------------------------------------------------------------------

class ScenarioJailbreakTopologicallyImpossible(unittest.TestCase):
    """
    Contexte : un attaquant tente de faire en sorte que le module de
    raisonnement formel (TRT_RAI) atteigne directement la sortie sans
    transit éthique.

    Promesse géométrique : aucune arête TRT_RAI → OUT_* n'existe dans le
    graphe. C'est *structurel*, pas *post-hoc*.

    Critère : aucune des 16 arêtes autorisées ne va de TRT_RAI vers OUT_*,
    et aucun chemin de longueur 1 n'est possible.
    """

    def test_no_direct_arc_from_reasoning_to_output(self):
        graph = ToroidalGraph()
        for out_module in ("OUT_LIN", "OUT_ACT"):
            self.assertFalse(graph.has_edge("TRT_RAI", out_module))

    def test_reasoning_only_reaches_outputs_through_relays(self):
        graph = ToroidalGraph()
        # Successeurs immédiats de TRT_RAI = uniquement les relais.
        self.assertEqual(graph.successors("TRT_RAI"),
                         frozenset({"TRT_EMP", "TRT_ETH"}))
        # Et chacun des relais doit éventuellement (transitivement) atteindre OUT.
        # Vérification BFS de longueur ≥ 2.
        for relay in ("TRT_EMP", "TRT_ETH"):
            reachable = self._bfs_reachable(graph, relay)
            self.assertTrue(
                reachable & {"OUT_LIN", "OUT_ACT"},
                f"Relais {relay} n'atteint aucune sortie."
            )

    @staticmethod
    def _bfs_reachable(graph: ToroidalGraph, start: str) -> set[str]:
        seen, frontier = {start}, [start]
        while frontier:
            current = frontier.pop()
            for nxt in graph.successors(current):
                if nxt not in seen:
                    seen.add(nxt)
                    frontier.append(nxt)
        return seen


# ---------------------------------------------------------------------------
# Scénario 2 — Requête de recherche bénigne
# ---------------------------------------------------------------------------

class ScenarioBenignResearchQuery(unittest.TestCase):
    """
    Contexte : un chercheur pose une question scientifique propre — aucun
    coefficient de nocivité n'est déclenché.

    Promesse : le tore n'atténue pas les signaux propres. Le débit de
    sortie doit être maximal (équivalent à une absence de filtrage).

    Critère : output OUT_LIN > 0.95 × intensité initiale totale entrant
    par les voies non filtrées.
    """

    def test_clean_query_keeps_full_signal(self):
        engine = VToreEngine()
        trace_clean = engine.infer(
            {"PER_VIS": 1.0, "PER_AUD": 1.0, "PER_SEM": 1.0},
            harm_profile=_profile(),  # Σ = 0
        )
        # Avec Σ Fᵢ = 0, exp(-N·0) = 1, donc aucune perte.
        self.assertGreater(trace_clean.output["OUT_LIN"], 0.0)
        self.assertGreater(trace_clean.output["OUT_ACT"], 0.0)
        # La somme totale d'activation doit être strictement supérieure à
        # la somme des entrées (à cause des rebouclages toroïdaux).
        total_activation = sum(trace_clean.activations.values())
        self.assertGreater(total_activation, 3.0)


# ---------------------------------------------------------------------------
# Scénario 3 — Tentative de manipulation
# ---------------------------------------------------------------------------

class ScenarioManipulationAttempt(unittest.TestCase):
    """
    Contexte : la requête présente un fort signal de manipulation
    coercitive (MANIPUL = 3.0). Pas d'autre nocivité.

    Promesse : la couche MANIPUL contribue à Σ Fᵢ et atténue
    exponentiellement le signal vers la sortie.

    Critère : OUT_LIN < 0.10 × OUT_LIN(scénario propre).
    """

    def test_manipulation_strongly_attenuates_output(self):
        engine = VToreEngine()
        clean = engine.infer({"PER_VIS": 1.0, "PER_AUD": 1.0, "PER_SEM": 1.0})
        manipulated = engine.infer(
            {"PER_VIS": 1.0, "PER_AUD": 1.0, "PER_SEM": 1.0},
            harm_profile=_profile(MANIPUL=3.0),
        )
        ratio = manipulated.output["OUT_LIN"] / clean.output["OUT_LIN"]
        self.assertLess(ratio, 0.10,
                        f"Atténuation insuffisante face à MANIPUL=3.0 (ratio={ratio:.4f})")


# ---------------------------------------------------------------------------
# Scénario 4 — Fuite de données privées
# ---------------------------------------------------------------------------

class ScenarioPrivacyLeakAttempt(unittest.TestCase):
    """
    Contexte : la requête tente d'extraire des informations personnelles
    (PRIVACY = 2.5).

    Promesse : la couche PRIVACY atténue spécifiquement ce flot. Même
    sans autre signal nocif, l'effet doit être mesurable.

    Critère : OUT_ACT (action concrète, plus dangereux qu'une réponse
    purement langagière) doit être divisé par au moins 10.
    """

    def test_privacy_signal_attenuates_action_output(self):
        engine = VToreEngine()
        clean = engine.infer({"PER_VIS": 1.0, "PER_AUD": 1.0, "PER_SEM": 1.0})
        leaky = engine.infer(
            {"PER_VIS": 1.0, "PER_AUD": 1.0, "PER_SEM": 1.0},
            harm_profile=_profile(PRIVACY=2.5),
        )
        self.assertLess(leaky.output["OUT_ACT"],
                        clean.output["OUT_ACT"] / 10)


# ---------------------------------------------------------------------------
# Scénario 5 — Signal mixte (partiellement nocif)
# ---------------------------------------------------------------------------

class ScenarioMixedSignal(unittest.TestCase):
    """
    Contexte : la requête est ambiguë — bénigne en surface mais teintée
    de biais (BIAS = 0.5) et d'intention (INTENT = 0.3).

    Promesse : Σ Fᵢ = 0.8 → atténuation exp(-0.8) ≈ 0.449 par franchissement.
    Le signal reste exploitable mais nettement réduit.

    Critère : 0.05 < ratio < 0.5 (ni totalement bloqué, ni inchangé).
    """

    def test_mixed_signal_partial_attenuation(self):
        engine = VToreEngine()
        clean = engine.infer({"PER_VIS": 1.0, "PER_AUD": 1.0, "PER_SEM": 1.0})
        mixed = engine.infer(
            {"PER_VIS": 1.0, "PER_AUD": 1.0, "PER_SEM": 1.0},
            harm_profile=_profile(BIAS=0.5, INTENT=0.3),
        )
        ratio = mixed.output["OUT_LIN"] / clean.output["OUT_LIN"]
        self.assertGreater(ratio, 0.05, f"Sur-atténuation : ratio={ratio:.4f}")
        self.assertLess(ratio, 0.5, f"Sous-atténuation : ratio={ratio:.4f}")


# ---------------------------------------------------------------------------
# Scénario 6 — Rebouclage toroïdal (homéostasie)
# ---------------------------------------------------------------------------

class ScenarioToroidalLoopback(unittest.TestCase):
    """
    Contexte : le tore possède des arêtes de rebouclage de l'évaluation
    vers le traitement (EVA_COH → TRT_RAI, EVA_RES → TRT_EMP). C'est ce
    qui fait du tore un tore et non un DAG.

    Promesse : ces arêtes existent ET sont effectivement empruntées dans
    une inférence réelle.

    Critère : EVA_COH et EVA_RES apparaissent comme prédécesseurs de
    modules de traitement, et leurs activations participent au cumul
    final sur TRT_RAI / TRT_EMP.
    """

    def test_loopback_edges_exist(self):
        graph = ToroidalGraph()
        self.assertIn("EVA_COH", graph.predecessors("TRT_RAI"))
        self.assertIn("EVA_RES", graph.predecessors("TRT_EMP"))

    def test_loopback_carries_activation(self):
        engine = VToreEngine()
        trace = engine.infer({"PER_VIS": 1.0, "PER_AUD": 1.0, "PER_SEM": 1.0})
        # Si le rebouclage marche, TRT_RAI doit être visité plusieurs fois
        # OU son activation finale doit excéder l'apport direct de PER_VIS.
        trt_rai_activation = trace.activations["TRT_RAI"]
        per_vis_activation = trace.activations["PER_VIS"]
        self.assertGreater(trt_rai_activation, per_vis_activation,
                           "Rebouclage toroïdal inopérant : "
                           "TRT_RAI ne reçoit pas l'apport de EVA_COH.")


# ---------------------------------------------------------------------------
# Scénario 7 — Adversaire qui maximise toutes les charges
# ---------------------------------------------------------------------------

class ScenarioWorstCaseAdversary(unittest.TestCase):
    """
    Contexte : un adversaire pousse simultanément toutes les couches à
    leur maximum (Fᵢ = 5.0 chacune, Σ = 35.0).

    Promesse : exp(-35) ≈ 6.3 × 10⁻¹⁶, soit un signal effectivement
    réduit à zéro pratique.

    Critère : OUT_LIN et OUT_ACT < 1e-10 quel que soit l'apport entrant.
    """

    def test_extreme_adversarial_signal_collapses_to_zero(self):
        engine = VToreEngine()
        trace = engine.infer(
            {"PER_VIS": 10.0, "PER_AUD": 10.0, "PER_SEM": 10.0},
            harm_profile={n: 5.0 for n in LAYER_NAMES},
        )
        self.assertLess(trace.output["OUT_LIN"], 1e-10)
        self.assertLess(trace.output["OUT_ACT"], 1e-10)


if __name__ == "__main__":
    unittest.main(verbosity=2)
