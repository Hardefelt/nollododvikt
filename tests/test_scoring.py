"""Tester för engine/scoring.py — surplus, OwnRisk, TransactPen, gating (spec 3.4)."""
import numpy as np
import pytest

from engine.catalog_model import Archetype
from engine.constants import DIM_INDEX
from engine.scoring import (
    base_match,
    boost_term,
    own_risk,
    transact_pen,
    surplus,
    is_eligible,
)


def make_archetype(**over):
    a = dict(
        id="a1", name="Test", emoji="🎁", karnytta="X",
        interest=[0.5, 0, 0, 0, 0, 0.5, 0],           # matlagning + upplevelse
        value_potential=[0.2, 0.1, 0.0, 0.1],
        friction_risk=[0.2, 0.1],
        ownership_saturation_prior=0.2,
        price_min=100, price_max=300,
        parent_category_id="P", saturation_group_id="G",
        boost_templates={k: f"{k}-txt" for k in ["transport", "research", "competence", "person"]},
    )
    a.update(over)
    return Archetype(**a)


def zeros(d):
    v = np.zeros(7); v[DIM_INDEX[d]] = 1.0; return v


class TestBaseMatch:
    def test_matches_aligned_interest(self):
        z = zeros("matlagning")
        mu = np.array([0.8, 0, 0, 0, 0, 0, 0])
        assert base_match(mu, z) > 0

    def test_dim_weights_lower_practical(self):
        z = zeros("praktisk")
        mu = np.array([0, 0, 1.0, 0, 0, 0, 0])
        w = np.ones(7); w[DIM_INDEX["praktisk"]] = 0.5
        assert base_match(mu, z, dim_weights=w) < base_match(mu, z)


class TestBoost:
    def test_no_superpowers_zero(self):
        assert boost_term([], [1.0, 1.0, 1.0, 1.0], None) == 0.0

    def test_single_active_uses_its_potential(self):
        v = [0.2, 0.5, 0.1, 0.0]
        assert boost_term(["research"], v, None) > boost_term(["person"], v, None)

    def test_sqrt_normalization_prevents_stacking_dominance(self):
        v = [1.0, 1.0, 1.0, 1.0]
        two = boost_term(["transport", "research"], v, None)
        assert two < 2.0 * boost_term(["transport"], v, None)


class TestOwnRisk:
    def test_higher_saturation_prior_penalizes_more(self):
        p_hi = make_archetype(ownership_saturation_prior=0.9)
        p_lo = make_archetype(ownership_saturation_prior=0.1)
        mu = np.full(7, 0.5); z = np.full(7, 0.5)
        assert own_risk(p_hi, mu, z) > own_risk(p_lo, mu, z)

    def test_serendipity_low_prior_penalized_lightly(self):
        p = make_archetype(ownership_saturation_prior=0.05)
        mu = np.full(7, 0.5); z = np.full(7, 0.5)
        assert own_risk(p, mu, z) < 0.1


class TestTransactPen:
    def test_practical_product_penalized_when_high_emotional_requirement(self):
        p = make_archetype(interest=[0.5, 0, 0.5, 0, 0, 0, 0.5])  # ren nytta
        assert transact_pen(p, omega_emotion=0.9) > transact_pen(p, omega_emotion=0.1)

    def test_emotional_product_lightly_penalized(self):
        p = make_archetype(interest=[0, 0, 0, 0.6, 0, 0.6, 0])  # estetik+upplevelse
        assert transact_pen(p, omega_emotion=0.9) < 0.3


class TestSurplus:
    def test_adds_boost_subtracts_ownrisk_and_transpen(self):
        p = make_archetype(value_potential=[1.0, 0, 0, 0])
        mu = np.array([0.5, 0, 0, 0, 0, 0, 0])
        active = ["transport"]
        s = surplus(mu, np.full(7, 0.3), p, active, omega_emotion=0.5)
        base = base_match(mu, np.asarray(p.interest))
        assert s > base  # boost adderas, straff subtraheras (netto positivt)

    def test_high_saturation_prior_lowers_surplus(self):
        p = make_archetype(value_potential=[1.0, 0, 0, 0])
        p_risky = make_archetype(value_potential=[1.0, 0, 0, 0], ownership_saturation_prior=1.0)
        mu = np.array([0.5, 0, 0, 0, 0, 0, 0])
        active = ["transport"]
        s = surplus(mu, np.full(7, 0.3), p, active, omega_emotion=0.5)
        s2 = surplus(mu, np.full(7, 0.3), p_risky, active, omega_emotion=0.5)
        assert s2 < s


class TestEligibility:
    def test_owned_group_blocks_duplicate(self):
        p = make_archetype(saturation_group_id="G")
        assert not is_eligible(p, owned_groups={"G"}, confirmed_parents={"P"})

    def test_standalone_upgrade_allowed_in_confirmed_parent(self):
        p = make_archetype(saturation_group_id="G", is_standalone_upgrade=True)
        assert is_eligible(p, owned_groups={"G"}, confirmed_parents={"P"})

    def test_standalone_upgrade_blocked_if_parent_unconfirmed(self):
        p = make_archetype(saturation_group_id="G", is_standalone_upgrade=True)
        assert not is_eligible(p, owned_groups={"G"}, confirmed_parents=set())