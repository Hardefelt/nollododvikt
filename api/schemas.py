"""Pydantic-scheman för API-lagret (spec 2/3 — rent kontrakt mellan steg 1–3)."""
from typing import List, Literal, Optional
from pydantic import BaseModel, Field

from engine.constants import RELATION_BASE_VAR, SUPERPOWERS


class InitRequest(BaseModel):
    budget_min: float = Field(ge=0)
    budget_max: float
    relation: str
    superpowers: List[str] = []

    @property
    def names(self):
        return [s for s in self.superpowers if s in SUPERPOWERS]


class SwipeRequest(BaseModel):
    card_id: str
    direction: Literal["right", "left", "up", "down"]


class AdjustRequest(BaseModel):
    mode: Literal["less_practical", "lower_risk"]


class CardOut(BaseModel):
    id: str
    name: str
    emoji: str
    karnytta: str
    price_mid: float


class SwipeOut(BaseModel):
    confidence: float
    done: bool
    n_sweeps: int
    next_card: Optional[CardOut] = None
    message: Optional[str] = None


class ResultItem(BaseModel):
    id: str
    name: str
    emoji: str
    karnytta: str
    price_mid: float
    surplus: float
    boost: str


class ResultsOut(BaseModel):
    items: List[ResultItem]


class InitOut(BaseModel):
    session_id: str
    confidence: float
    next_card: Optional[CardOut]