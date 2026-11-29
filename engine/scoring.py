"""Expected-surplus-scoring & gating (spec 3.4).

Ren numpy — ingen web/I/O. Alla termfunktioner tar arketypen med.
"""
import numpy as np

from engine.catalog_model import Archetype
from engine.constants import SUPERPOWERS, EMOTIONAL_DIMS, DIM_INDEX
from engine.hyper import HYPER


# ---------------------------------------------------------------- Strömbero

def emotional_score(p: Archetype) -> float:
    """Hur mycket av produkten som bär känslomässigt värde, 0..1."""
    vals = [p.interest[DIM_INDEX[d]] for d in EMOTIONAL_DIMS]
    return float(np.clip(np.mean(vals), 0.0, 1.0))


def base_match(mu: np.ndarray, z: np.ndarray, dim_weights=None) -> float:
    """Basmatchning mellan skattad smak μ och produktens intresseprofil z."""
    w = np.ones_like(mu) if dim_weights is None else dim_weights
    return float(np.dot(mu * w, z))


def boost_term(active: list, value_potential, hyper=None) -> float:
    """Normaliserad superkrafts-boost: (λV/√Ns)·Σ_active V_k. 0 om inga aktiva."""
    if hyper is None:
        hyper = HYPER
    if not active:
        return 0.0
    idx = {name: i for i, name in enumerate(SUPERPOWERS)}
    total = sum(float(value_potential[idx[k]]) for k in active if k in idx)
    if hyper.boost_norm_sqrt:
        total /= np.sqrt(len(active))
    return hyper.lambda_value * total


def own_risk(p: Archetype, mu: np.ndarray, z: np.ndarray, hyper=HYPER) -> float:
    """Betingat ägandestraff: 'en entusiast som gillar detta äger säkert redan
    basvaran'. Högt för uppenbara basvaror (≈1), lågt för nisch/serendipity."""
    overlap = max(0.0, float(np.dot(mu, z)))
    owns_prob = p.ownership_saturation_prior * (0.5 + 0.5 * overlap)
    return hyper.alpha_own * owns_prob


def transact_pen(p: Archetype, omega_emotion: float, hyper=HYPER) -> float:
    """Spärr mot transaktionella presenter (emotionell dödvikt). Högt när
    relationen kräver känslomässigt värde men produkten är ren nytta."""
    return hyper.beta_tx * omega_emotion * (1.0 - emotional_score(p))


# ---------------------------------------------------------------- Huvudfunktion

def surplus(
    mu: np.ndarray,
    var: np.ndarray,
    p: Archetype,
    active_superpowers: list,
    omega_emotion: float,
    dim_weights=None,
    friktion_multi: float = 1.0,
    passform_multi: float = 1.0,
    risk_multiplier: float = 1.0,
    hyper=HYPER,
) -> float:
    """Förväntat överskott S(p). Högre = mindre dödvikt.

    S = (μ⊙w)·z + boost − friktion − OwnRisk − TransactPen
    """
    z = np.asarray(p.interest, dtype=float)
    base = base_match(mu, z, dim_weights)
    boost = boost_term(active_superpowers, p.value_potential, hyper)

    avg_var = float(np.mean(var))
    R = np.asarray(p.friction_risk, dtype=float)
    friktion = avg_var * (
        hyper.lambda_friktion * friktion_multi * float(R[0])
        + hyper.lambda_passform * passform_multi * float(R[1]) * risk_multiplier
    )
    orisk = own_risk(p, mu, z, hyper)
    tpen = transact_pen(p, omega_emotion, hyper)

    return float(base + boost - friktion - orisk - tpen)


# ---------------------------------------------------------------- Gating

def is_eligible(p: Archetype, owned_groups, confirmed_parents) -> bool:
    """Mättnadslogik (spec 3.4): ägd grupp blockerar dubbletter; fristående
    uppgraderingar inom en bekräftad huvudkategori är fortfarande tillåtna."""
    if p.saturation_group_id in owned_groups:
        return bool(p.is_standalone_upgrade and p.parent_category_id in confirmed_parents)
    return True