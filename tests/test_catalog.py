"""Tester för catalog/schema.py & catalog/validate.py (spec 3.0 sanity check)."""
import os

import pytest

from catalog.schema import CatalogArchetype, CatalogFile
from catalog.validate import validate_archetype, spot_check_transport_competence
from catalog.loader import load_catalog
from engine.catalog_model import Archetype
from engine.constants import N_DIMS

SEED = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    "data", "seed_archetypes.json")


def make_schema(**over):
    d = dict(
        id="p1", name="P", emoji="🎁", karnytta="x",
        interest=[0.5] + [0.0] * (N_DIMS - 1),
        value_potential=[0.2, 0.1, 0.1, 0.1],
        friction_risk=[0.2, 0.1],
        ownership_saturation_prior=0.3,
        price_min=100, price_max=300,
        parent_category_id="Cat", saturation_group_id="Grp",
        boost_templates={k: f"{k}-txt" for k in ["transport", "research", "competence", "person"]},
    )
    d.update(over)
    return CatalogArchetype(**d)


class TestSchema:
    def test_requires_4_boost_templates(self):
        with pytest.raises(Exception):
            make_schema(boost_templates={})

    def test_requires_7_interest_dims(self):
        with pytest.raises(Exception):
            make_schema(interest=[0.5])

    def test_prior_within_bounds(self):
        with pytest.raises(Exception):
            make_schema(ownership_saturation_prior=1.5)

    def test_converts_to_engine(self):
        a = make_schema().to_engine()
        assert isinstance(a, Archetype) and a.price_mid == 200


class TestValidate:
    def test_clean_archetype_has_no_issues(self):
        a = make_schema().to_engine()
        assert validate_archetype(a) == []

    def test_zero_vector_flag(self):
        a = make_schema(interest=[0.0] * N_DIMS).to_engine()
        assert any("nollvektor" in i for i in validate_archetype(a))

    def test_price_order_flag(self):
        a = make_schema(price_min=300, price_max=100).to_engine()
        assert any("price_min" in i for i in validate_archetype(a))

    def test_missing_boost_template_flag(self):
        # bygg motorns dataclass direkt: schema-valideringen fångar tom mall redan
        a = make_schema().to_engine()
        a.boost_templates["person"] = ""
        assert any("boost_templates" in i for i in validate_archetype(a))


class TestSeedIntegrity:
    """Spec 4.4 — appen måste köras direkt utan nycklar på seed-filen."""

    def test_seed_exists_with_at_least_100(self):
        assert os.path.exists(SEED), "kör scripts/generate_seed.py först"
        cat = load_catalog(SEED)
        assert len(cat) >= 100

    def test_seed_passes_sanity(self):
        if not os.path.exists(SEED):
            pytest.skip("seed saknas")
        cat = load_catalog(SEED)
        issues = [j for p in cat for j in validate_archetype(p)]
        assert issues == [], f"seed-brister: {issues[:5]}"
        assert spot_check_transport_competence(cat)


class TestSpotCheck:
    def test_heavy_product_carries_transport_or_competence(self):
        heavy = Archetype(
            id="h1", name="H", emoji="📦", karnytta="x",
            interest=[0, 0, 0.8, 0, 0, 0, 0],      # praktisk = tung/komplex
            value_potential=[0.8, 0.1, 0.1, 0.1],  # transport 0.8
            friction_risk=[0.3, 0.6],
            ownership_saturation_prior=0.3, price_min=1, price_max=2,
            parent_category_id="P", saturation_group_id="G",
            boost_templates={k: "x" for k in ["transport", "research", "competence", "person"]},
        )
        light = Archetype(
            id="l1", name="L", emoji="🧦", karnytta="x",
            interest=[0.0] * N_DIMS,                # ej tung
            value_potential=[0.1, 0.1, 0.1, 0.1],
            friction_risk=[0.1, 0.1],
            ownership_saturation_prior=0.3, price_min=1, price_max=2,
            parent_category_id="P", saturation_group_id="G",
            boost_templates={k: "x" for k in ["transport", "research", "competence", "person"]},
        )
        assert spot_check_transport_competence([heavy])

    def test_all_missing_transport_competence_fails(self):
        bad = [
            Archetype(
                id=f"b{i}", name="B", emoji="📦", karnytta="x",
                interest=[0, 0, 0.8, 0, 0, 0, 0],
                value_potential=[0.0, 0.5, 0.0, 0.0],  # varken transport/competence
                friction_risk=[0.3, 0.8],
                ownership_saturation_prior=0.3, price_min=1, price_max=2,
                parent_category_id="P", saturation_group_id=f"G{i}",
                boost_templates={k: "x" for k in ["transport", "research", "competence", "person"]},
            )
            for i in range(5)
        ]
        assert not spot_check_transport_competence(bad, sample=5)