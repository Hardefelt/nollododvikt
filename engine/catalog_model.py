"""Produktarketypens DNA & samling (spec 3.1).

Engine-lagret är pydantic-fritt (ren numpy + dataclass) så motorn körs
deterministiskt och testbart utan servern. API-lagret serialiserar detta.
"""
from dataclasses import dataclass, field
from typing import Dict, List

from engine.constants import N_DIMS


@dataclass
class Archetype:
    id: str
    name: str
    emoji: str                  # ikon för kortet
    karnytta: str               # kort "kärnnytta" för UX-kortet

    interest: List[float]       # z: 7 intressedimensioner, [-1,1]
    value_potential: List[float]  # V: [transport, research, competence, person]
    friction_risk: List[float]    # R: [friktion, passformrisk]

    ownership_saturation_prior: float  # apriori-mättnadsrisk 0..1
    price_min: float
    price_max: float
    parent_category_id: str
    saturation_group_id: str
    is_standalone_upgrade: bool = False

    # 4 förgenererade boost-instruktioner, nycklar = SUPERPOWERS
    boost_templates: Dict[str, str] = field(default_factory=dict)

    @property
    def price_mid(self) -> float:
        return (self.price_min + self.price_max) / 2.0


# Typalias: mutation av ett flytande arketyps-ID
ArchetypeId = str