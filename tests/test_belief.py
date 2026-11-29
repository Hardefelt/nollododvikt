"""Tester för engine/belief.py — tillståndsuppdatering (spec 3.2, 3.3)."""
import numpy as np
import pytest

from engine.constants import N_DIMS, RELATION_BASE_VAR, OMEGA_EMOTION
from engine.belief import BeliefState


def make_z(fill: float):
    z = np.zeros(N_DIMS)
    z.fill(fill)
    return z


class TestInit:
    def test_neutral_mean_zero(self):
        assert np.allclose(BeliefState("partner").mu, 0.0)

    def test_variance_scales_with_relation(self):
        v = {r: BeliefState(r).var.sum() for r in RELATION_BASE_VAR}
        assert v["partner"] < v["familj"] < v["van"] < v["kollega"]

    def test_omega_emotion_higher_for_partner_and_friend(self):
        om = {r: BeliefState(r).omega_emotion for r in OMEGA_EMOTION}
        # partner & vän ställer högre krav på emotionellt värde än familj & kollega
        assert om["partner"] >= om["familj"]
        assert om["van"] >= om["kollega"]
        assert om["partner"] > 0 and om["kollega"] > 0

    def test_mu_clamped_to_minusone_one(self):
        b = BeliefState("partner")
        b.mu += 3.0
        b.clamp()
        assert b.mu.max() <= 1.0
        assert b.mu.min() >= -1.0


class TestUpdate:
    def test_right_pulls_mean_toward_z_and_raises_confidence(self):
        b = BeliefState("van")
        z = make_z(0.8)
        var0 = b.var.sum()
        b.update_right(z)
        assert b.mu.mean() > 0
        assert b.var.sum() < var0

    def test_left_pulls_mean_away_from_z(self):
        b = BeliefState("van")
        b.update_left(make_z(0.8))
        assert b.mu.mean() < 0

    def test_down_increases_uncertainty_keeps_mean(self):
        b = BeliefState("van")
        mu0 = b.mu.copy()
        var0 = b.var.sum()
        b.update_down(make_z(0.8))
        assert np.allclose(b.mu, mu0)
        assert b.var.sum() > var0

    def test_up_confirms_saturation_and_parent(self):
        b = BeliefState("van")
        b.update_up(parent="Sverige_Kok", group="Kok_Kaffe_Te")
        assert "Kok_Kaffe_Te" in b.owned_groups
        assert "Sverige_Kok" in b.confirmed_parents
        assert b.mu.mean() > 0  # liten intresse-bump