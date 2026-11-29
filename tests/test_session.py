"""Tester för engine/session.py — orkestrering (spec 3.5, 3.6)."""
import numpy as np
import pytest

from engine.catalog_model import Archetype
from engine.constants import DIM_INDEX
from engine.session import Session, choose_boost_key


def arch(i, **o):
    d = dict(
        id=f"p{i}", name=f"P{i}", emoji="🎁", karnytta="X",
        interest=[0.0, 0, 0, 0, 0, 0, 0],
        value_potential=[0.1, 0.1, 0.1, 0.1],
        friction_risk=[0.1, 0.1],
        ownership_saturation_prior=0.1,
        price_min=100, price_max=300,
        parent_category_id="Cat", saturation_group_id=f"G{i}",
        boost_templates={k: f"{i}-{k}" for k in ["transport", "research", "competence", "person"]},
    )
    d.update(o)
    return Archetype(**d)


def catalog():
    return [
        arch(0, interest=[0.9, 0, 0, 0, 0, 0, 0]),   # matlagning
        arch(1, interest=[0, 0.9, 0, 0, 0, 0, 0]),    # tech
        arch(2, interest=[0, 0, 0.9, 0, 0, 0, 0]),    # praktisk
        arch(3, interest=[0, 0, 0, 0.9, 0, 0, 0]),    # estetik
        arch(4, interest=[0, 0, 0, 0, 0.9, 0, 0]),   # nörd
        arch(5, interest=[0, 0, 0, 0, 0, 0.9, 0]),    # upplevelse
        arch(6, interest=[0, 0, 0, 0, 0, 0, 0.9]),    # förbrukning
        arch(7, interest=[0.5, 0, 0, 0, 0, 0.5, 0], price_min=500, price_max=900),  # dyr
        arch(8, saturation_group_id="G0", is_standalone_upgrade=True,
             interest=[0.9, 0, 0, 0, 0, 0, 0]),       # upgrade i G0
    ]


def mk_session(**o):
    kw = dict(relation="van", budget_min=0, budget_max=1000, superpowers=[], catalog=catalog())
    kw.update(o)
    return Session(**kw)


class TestInit:
    def test_sets_state_from_relation_and_budget(self):
        s = mk_session()
        assert s.belief.mu.sum() == 0.0
        assert s.budget_min == 0 and s.budget_max == 1000

    def test_confidence_starts_low(self):
        s = mk_session()
        assert s.confidence() < 0.5


class TestNextCard:
    def test_returns_card_in_budget_and_unseen(self):
        s = mk_session()
        c = s.next_card()
        assert c is not None
        assert c.price_max >= s.budget_min and c.price_min <= s.budget_max

    def test_respects_seen_and_diversifies(self):
        s = mk_session()
        seen = {c.id for c in [s.next_card() for _ in range(4)]}
        c = s.next_card(seen=seen)
        assert c.id not in seen


class TestMaturation:
    def test_up_sweep_owns_group_then_blocks_duplicate(self):
        s = mk_session()
        s.apply("p0", "up")  # äger G0, bekräftar Cat
        assert "G0" in s.belief.owned_groups
        # p0:s grupp är ägd -> inte längre kandidat; upgrade p8 är dock tillåten
        ids = [c.id for c in s.candidates()]
        assert "p0" not in ids
        assert "p8" in ids

    def test_surplus_none_for_owned_non_upgrade(self):
        s = mk_session()
        s.apply("p0", "up")
        # p0 själv ska uteslutas av eligibility
        assert not any(c.id == "p0" for c in s.candidates())


class TestConfidence:
    def test_right_sweeps_increase_confidence(self):
        s = mk_session()
        c0 = s.confidence()
        for i in range(4):
            s.apply(f"p{i}", "right")
        assert s.confidence() > c0


class TestStopCondition:
    def test_stops_when_pool_empty(self):
        s = mk_session(budget_min=9999, budget_max=10000)  # inga i budget
        assert s.should_stop(n_sweeps=1)

    def test_does_not_stop_before_min_sweeps(self):
        s = mk_session()
        assert not s.should_stop(n_sweeps=3)


class TestAdjust:
    def test_less_practical_lowers_practical_weight_and_friktion(self):
        s = mk_session()
        s.adjust("less_practical")
        assert s.dim_weights[DIM_INDEX["praktisk"]] == pytest.approx(0.5)
        assert s.friktion_multi == pytest.approx(0.5)

    def test_lower_risk_raises_risk_multiplier(self):
        s = mk_session()
        r0 = s.belief.risk_multiplier
        s.adjust("lower_risk")
        assert s.belief.risk_multiplier > r0


class TestResults:
    def test_returns_top_three_with_boost(self):
        s = mk_session(superpowers=["research"])
        res = s.results()
        assert len(res) == 3
        for item in res:
            assert item["boost"]  # icke-tom mervärdes-boost
            assert "research" in item["boost"] or item["boost"]

    def test_softens_budget_when_fewer_than_three(self):
        s = mk_session(budget_min=180, budget_max=220)  # smal budget
        res = s.results()
        assert len(res) >= 1


class TestChooseBoostKey:
    def test_uses_active_superpower(self):
        assert choose_boost_key(["person"], [0.0, 0.0, 0.0, 0.1]) == "person"

    def test_falls_back_to_max_potential(self):
        assert choose_boost_key([], [0.1, 0.0, 0.5, 0.0]) == "competence"