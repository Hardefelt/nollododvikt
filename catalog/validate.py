"""Automatisk rimlighetskontroll för katalogen (spec 3.0, sanity check).

Körs av build_catalog.py och av tester. Returnerar en lista med problem
(icke-raise) så att pipelinen både kan logga varningar och hårda fel.
"""
import random

from engine.constants import N_DIMS, SUPERPOWERS, DIM_INDEX
from engine.catalog_model import Archetype


def validate_archetype(p: Archetype) -> list:
    issues = []
    if sum(abs(v) for v in p.interest) < 1e-9:
        issues.append(f"{p.id}: interest är ren nollvektor")
    if sum(abs(v) for v in p.value_potential) < 1e-9:
        issues.append(f"{p.id}: value_potential är ren nollvektor")
    if p.price_min >= p.price_max:
        issues.append(f"{p.id}: price_min ({p.price_min}) >= price_max ({p.price_max})")
    if not (0.0 <= p.ownership_saturation_prior <= 1.0):
        issues.append(f"{p.id}: ownership_saturation_prior utanför [0,1]")
    for k in SUPERPOWERS:
        if not (p.boost_templates.get(k) or "").strip():
            issues.append(f"{p.id}: tom boost_templates[{k}]")
    return issues


def spot_check_transport_competence(archetypes, sample=20, heavy_threshold=0.6,
                                    require_value=0.6, fatal_ratio=0.3, seed=7):
    """Stickprov: tunga/komplexa varor ska ha höga Transport eller Kompetens.

    'Tung/komplex' = produktens friktion_risk[1] (passform/storelek) eller dess
    nyttointresse (praktisk/tech) är högt. Varje sådan kräver
    value_potential[transport] eller value_potential[competence] ≥ require_value.
    Returnerar True om andelen brister < fatal_ratio.
    """
    heavy = [
        p for p in archetypes
        if p.friction_risk[1] >= heavy_threshold
        or p.interest[DIM_INDEX["praktisk"]] >= heavy_threshold
        or p.interest[DIM_INDEX["tech"]] >= heavy_threshold
    ]
    if not heavy:
        return True
    rng = random.Random(seed)
    sample = [rng.choice(heavy) for _ in range(min(sample, len(heavy)))]
    bad = 0
    for p in sample:
        v = p.value_potential
        if not (v[SUPERPOWERS.index("transport")] >= require_value
                or v[SUPERPOWERS.index("competence")] >= require_value):
            bad += 1
    return (bad / len(sample)) < fatal_ratio