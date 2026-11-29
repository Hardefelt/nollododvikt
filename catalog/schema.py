"""Pydantic-schema för produktarketyper (spec 3.0 "structured outputs").

Denna modell används av build_catalog.py för att tvinga LLM:n att svara mot
ett strikt JSON-schema, och för att läsa in seed-filen. to_engine() konverterar
till motorns dataclass.
"""
from typing import Dict, List
from pydantic import BaseModel, Field, field_validator

from engine.catalog_model import Archetype
from engine.constants import N_DIMS, SUPERPOWERS


class CatalogArchetype(BaseModel):
    id: str
    name: str
    emoji: str = "🎁"
    karnytta: str

    interest: List[float] = Field(min_length=N_DIMS, max_length=N_DIMS)
    value_potential: List[float] = Field(min_length=4, max_length=4)
    friction_risk: List[float] = Field(min_length=2, max_length=2)

    ownership_saturation_prior: float = Field(ge=0.0, le=1.0)
    price_min: float = Field(ge=0.0)
    price_max: float = Field(ge=0.0)
    parent_category_id: str
    saturation_group_id: str
    is_standalone_upgrade: bool = False

    boost_templates: Dict[str, str]

    @field_validator("friction_risk")
    @classmethod
    def _clamp_friction(cls, v):
        return [max(0.0, min(1.0, x)) for x in v]

    @field_validator("boost_templates")
    @classmethod
    def _require_4_keys(cls, v):
        missing = [k for k in SUPERPOWERS if not v.get(k)]
        if missing:
            raise ValueError(f"saknar boost_templates för: {missing}")
        return v

    def to_engine(self) -> Archetype:
        return Archetype(
            id=self.id, name=self.name, emoji=self.emoji, karnytta=self.karnytta,
            interest=list(self.interest), value_potential=list(self.value_potential),
            friction_risk=list(self.friction_risk),
            ownership_saturation_prior=self.ownership_saturation_prior,
            price_min=self.price_min, price_max=self.price_max,
            parent_category_id=self.parent_category_id,
            saturation_group_id=self.saturation_group_id,
            is_standalone_upgrade=self.is_standalone_upgrade,
            boost_templates=dict(self.boost_templates),
        )


class CatalogFile(BaseModel):
    version: str = "1.0"
    archetypes: List[CatalogArchetype]