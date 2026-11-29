"""Hyperparametrar för NollDödvikt-motorn (spec 3.3–3.6).

Kalibreras i tests/test_simulation.py; uppdateras därifrån, inte här.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Hyper:
    # --- Svepuppdatering (3.3) ---
    update_noise: float = 0.30        # mätbrus i Kalman-liknande gain
    down_uncertainty_grow: float = 0.20   # Δσ² per "vet ej"-svep
    up_interest_bump: float = 0.25    # μ-bump vid "har redan"

    # --- Scoring (3.4) ---
    lambda_value: float = 0.60        # vikt på superkrafts-boost
    lambda_friktion: float = 0.45     # vikt på friktions-straff
    lambda_passform: float = 0.80     # vikt på passforms-risk (extra)
    boost_norm_sqrt: bool = True      # dela med √Ns för att inte dränka smak
    alpha_own: float = 0.70           # vikt på OwnRisk (betingat ägandestraff)
    beta_tx: float = 0.60             # vikt på TransactPen (känslomässig dödvikt)
    emotional_floor: float = 0.0      # lägsta emotional_score (0..1)

    # --- Aktiv inlärning / konvergens (3.5) ---
    conf_threshold: float = 0.70      # stopp när konfidens ≥ detta
    min_sweeps: int = 6               # tidigast stopp
    max_sweeps: int = 10              # absolut stopp
    diversity_penalty: float = 0.30   # straff mot nyligen sedda kort
    recent_k: int = 4                 # antal nyliga kort i diversitets-straff
    empty_pool_budget_soften: float = 0.30  # ±30% budget-utjämning (3.5)

    # --- Omviktning (3.6) ---
    practical_weight_less: float = 0.50  # "mindre praktiskt": sänk praktisk dim
    friktion_less: float = 0.50          # ...och sänk friktions-straff
    risk_raise: float = 1.60             # "lägre risk": höj riskvikter
    friktion_lower_risk: float = 1.40    # ...samt friktion


HYPER = Hyper()