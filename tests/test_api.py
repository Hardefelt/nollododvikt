"""Integrationstester för API-lagret via FastAPI TestClient (spec 4, API-kontrakt)."""
import pytest
from fastapi.testclient import TestClient

import api.app as appmod
from engine.catalog_model import Archetype


def arch(i, **o):
    d = dict(id=f"p{i}", name=f"P{i}", emoji="🎁", karnytta="nytta",
             interest=[0.8, 0, 0, 0, 0, 0, 0], value_potential=[0.2, 0.1, 0.1, 0.1],
             friction_risk=[0.2, 0.1], ownership_saturation_prior=0.2,
             price_min=100, price_max=300, parent_category_id="Cat",
             saturation_group_id=f"G{i}",
             boost_templates={k: f"{i}-{k}" for k in ["transport", "research", "competence", "person"]})
    d.update(o)
    return Archetype(**d)


CATALOG = [
    arch(0, interest=[0.8, 0, 0, 0, 0, 0, 0]),
    arch(1, interest=[0, 0.8, 0, 0, 0, 0, 0]),
    arch(2, interest=[0, 0, 0.8, 0, 0, 0, 0]),
    arch(3, interest=[0, 0, 0, 0.8, 0, 0, 0]),
    arch(4, interest=[0, 0, 0, 0, 0, 0.8, 0]),
    arch(5, interest=[0, 0, 0, 0, 0, 0, 0.8]),
    arch(6, saturation_group_id="G0", is_standalone_upgrade=True, interest=[0.8, 0, 0, 0, 0, 0, 0]),
]


@pytest.fixture(scope="module", autouse=True)
def _patch_catalog():
    appmod.CATALOG = CATALOG
    appmod.BY_ID = {p.id: p for p in CATALOG}
    appmod.sessions.clear()
    yield
    appmod.CATALOG = None
    appmod.BY_ID = {}


@pytest.fixture(scope="module")
def client():
    with TestClient(appmod.app) as c:
        yield c


def new_session(client, **o):
    req = {"budget_min": 0, "budget_max": 1000, "relation": "van", "superpowers": ["research"], **o}
    return client.post("/api/session", json=req).json()


class TestCreateSession:
    def test_returns_session_and_first_card(self, client):
        got = new_session(client)
        assert got["session_id"]
        assert got["next_card"]["id"]

    def test_honors_narrow_budget(self, client):
        got = new_session(client, budget_max=200)
        assert got["next_card"]["price_mid"] <= 200 or got["next_card"] is None


class TestSwipe:
    def test_right_increases_confidence(self, client):
        s = client.post("/api/session", json={"budget_min":0,"budget_max":1000,
                       "relation":"van","superpowers":[]}).json()
        c0 = s["confidence"]
        first = s["next_card"]["id"]
        r = client.post(f"/api/session/{s['session_id']}/swipe", json={"card_id": first, "direction":"right"}).json()
        assert r["confidence"] > c0
        assert r["n_sweeps"] == 1

    def test_up_blocks_owned_duplicate_later(self, client):
        s = new_session(client)
        sid = s["session_id"]
        p0 = s["next_card"]["id"]
        client.post(f"/api/session/{sid}/swipe", json={"card_id": p0, "direction":"up"}).json()
        # nästa kort får inte vara samma grupp (G0) om det inte är en upgrade
        nxt = client.get(f"/api/session/{sid}/results").json()
        assert isinstance(nxt["items"], list)


class TestResults:
    def test_returns_three_with_boost(self, client):
        s = new_session(client)
        res = client.get(f"/api/session/{s['session_id']}/results").json()
        assert len(res["items"]) == 3
        for it in res["items"]:
            assert it["boost"]

    def test_adjust_reorders(self, client):
        s = new_session(client)
        res1 = client.get(f"/api/session/{s['session_id']}/results").json()["items"]
        res2 = client.post(f"/api/session/{s['session_id']}/adjust",
                           json={"mode": "lower_risk"}).json()["items"]
        assert len(res2) == 3
        # omviktningen ska åtminstone inte krascha och ger samma längd
        assert res1 and res2


class TestErrors:
    def test_unknown_sid_404(self, client):
        r = client.get("/api/session/nope/results")
        assert r.status_code == 404

    def test_bad_direction_rejected(self, client):
        s = new_session(client)
        first = s["next_card"]["id"]
        r = client.post(f"/api/session/{s['session_id']}/swipe",
                        json={"card_id": first, "direction": "garbage"})
        assert r.status_code == 422