"""FastAPI-gateway: rent kontrakt mellan UX-stegen 1–3 (spec 4).

Lägger ingen algoritm — bara översätter HTTP ↔ engine.Session. Katalogen
laddas lat: från data/catalog.json (pipelinen) om den finns, annars direkt
från data/seed_archetypes.json. Lazy så appen startar oavsett och testerna
kan stuba in en liten katalog.
"""
import os
import uuid

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles

from api.schemas import (
    InitRequest, SwipeRequest, AdjustRequest,
    InitOut, CardOut, SwipeOut, ResultsOut, ResultItem,
)
from catalog.loader import load_catalog
from engine.session import Session

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CATALOG_PATH = os.path.join(ROOT, "data", "catalog.json")
SEED_PATH = os.path.join(ROOT, "data", "seed_archetypes.json")

CATALOG = None  # lazy cache; sätts av get_catalog() första anropet


def get_catalog():
    global CATALOG
    if CATALOG is None:
        path = CATALOG_PATH if os.path.exists(CATALOG_PATH) else SEED_PATH
        if not os.path.exists(path):
            raise HTTPException(503, f"Ingen katalog: saknar {SEED_PATH}")
        CATALOG = load_catalog(path)
    return CATALOG


def by_id():
    return {p.id: p for p in get_catalog()}


app = FastAPI(title="NollDödvikt", version="1.0")
sessions = {}


def _to_card(p=None):
    if p is None:
        return None
    return CardOut(id=p.id, name=p.name, emoji=p.emoji, karnytta=p.karnytta,
                   price_mid=round(p.price_mid))


@app.post("/api/session", response_model=InitOut)
def create_session(req: InitRequest):
    sid = uuid.uuid4().hex[:12]
    s = Session(relation=req.relation, budget_min=req.budget_min,
                budget_max=req.budget_max, superpowers=req.names, catalog=get_catalog())
    sessions[sid] = s
    return InitOut(session_id=sid, confidence=round(s.confidence(), 3),
                   next_card=_to_card(s.next_card()))


@app.post("/api/session/{sid}/swipe", response_model=SwipeOut)
def swipe(sid: str, req: SwipeRequest):
    s = sessions.get(sid)
    if s is None:
        raise HTTPException(404, "session hittades inte")
    if req.card_id not in by_id():
        raise HTTPException(404, "kort hittades inte")
    s.apply(req.card_id, req.direction)
    n = len(s.seen)
    done = s.should_stop(n)
    if done:
        return SwipeOut(confidence=round(s.confidence(), 3), done=True, n_sweeps=n,
                        message="Sveploopen avslutad — visa resultat.")
    return SwipeOut(confidence=round(s.confidence(), 3), done=False, n_sweeps=n,
                    next_card=_to_card(s.next_card()))


@app.get("/api/session/{sid}/results", response_model=ResultsOut)
def results(sid: str):
    s = sessions.get(sid)
    if s is None:
        raise HTTPException(404, "session hittades inte")
    return ResultsOut(items=[ResultItem(**r) for r in s.results()])


@app.post("/api/session/{sid}/adjust", response_model=ResultsOut)
def adjust(sid: str, req: AdjustRequest):
    s = sessions.get(sid)
    if s is None:
        raise HTTPException(404, "session hittades inte")
    s.adjust(req.mode)
    return ResultsOut(items=[ResultItem(**r) for r in s.results()])


# Statisk frontend
WEB_DIR = os.path.join(ROOT, "web")
if os.path.isdir(WEB_DIR):
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")