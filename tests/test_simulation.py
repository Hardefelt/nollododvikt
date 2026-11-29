"""Syntetisk kvalitetskontroll (spec 4.3).

Genererar N mottagare med KÄND sann preferensvektor t och simulerat ägande.
Kör hela sveploopen med sanna svar, och bevisar att vår rekommenderare
(a) konvergerar inom 6–10 svep och (b) ger signifikant högre SANT överskott
än slumpval och naiv skalärprodukt (medianviktorn t används för naive).

Gränsvärdena är valda med marginal så testet är stabilt, inte tight kalibrerat.
"""
import numpy as np
import pytest

from engine.catalog_model import Archetype
from engine.constants import DIMS, N_DIMS, SUPERPOWERS
from engine.hyper import HYPER
from engine.session import Session

RNG = np.random.default_rng(20261129)
N_RECEIVERS = 60


def _clean(n):  # liten eps för att aldrig dela med 0
    return float(np.asarray(n).sum() + 1e-9)


def make_catalog(n_products=240):
    """Syntetisk katalog: varje produkt har ett primärt intresse + grupp.
    Basvaror (ej upgrade) får hög saturation_prior; upgrades låg."""
    cat = []
    for i in range(n_products):
        primary = int(i % N_DIMS)
        z = np.zeros(N_DIMS)
        z[primary] = 0.85
        z[(primary + 1) % N_DIMS] = 0.2          # lite bredare smak
        z[(primary + 3) % N_DIMS] = 0.15
        is_up = (i % 5 == 0)                     # ~20% står som fristående uppgradering
        # priorn korrelerar med "uppenbarhet": basvaror högre, men spridning
        prior = 0.15 if is_up else float(0.55 + 0.40 * ((i * 7) % 10) / 10)
        price = 100 + (i * 53) % 900
        value_potential = [0.1] * 4
        value_potential[(i + 1) % 4] = 0.5
        cat.append(Archetype(
            id=f"c{i}", name=f"Kategori-{DIMS[primary]} #{i}", emoji="🎁",
            karnytta=DIMS[primary], interest=list(z), value_potential=value_potential,
            friction_risk=[0.2, 0.15],
            ownership_saturation_prior=prior,
            price_min=price, price_max=price + 150,
            parent_category_id=DIMS[primary], saturation_group_id=f"grp-{DIMS[primary]}-{is_up}",
            is_standalone_upgrade=is_up,
            boost_templates={k: f"mall-{i}-{k}" for k in SUPERPOWERS},
        ))
    return cat


CATALOG = make_catalog()


def true_taste(rng):
    """Sann preferens: 2–3 dimensioner tydligt positiva, resten nära noll."""
    t = np.zeros(N_DIMS)
    dims = rng.choice(N_DIMS, size=3, replace=False)
    t[dims] = rng.uniform(0.6, 1.0, size=3)
    return t / np.linalg.norm(t)


def owned_sim(t, catalog):
    """Mottagaren äger uppenbara basvaror de gillar (saturation_prior hög + likhet)."""
    owned = set()
    for p in catalog:
        z = np.asarray(p.interest, dtype=float)
        sim = float(np.dot(t, z)) / (_clean(np.linalg.norm(z)))
        if (not p.is_standalone_upgrade) and p.ownership_saturation_prior > 0.5 and sim > 0.45:
            owned.add(p.saturation_group_id)
    return owned


def true_val(p, t, owned):
    z = np.asarray(p.interest, dtype=float)
    corr = float(np.dot(t, z)) / (_clean(np.linalg.norm(z)))
    if p.saturation_group_id in owned:
        corr -= 1.5  # present av något de redan äger = maximal dödvikt
    return corr


def simulate(catalog, t, owned, budget=(100, 1000)):
    s = Session(relation="van", budget_min=budget[0], budget_max=budget[1],
                superpowers=["research"], catalog=catalog)
    n = 0
    while not s.should_stop(n):
        card = s.next_card()
        if card is None:
            break
        z = np.asarray(card.interest, dtype=float)
        sim = float(np.dot(t, z)) / (_clean(np.linalg.norm(z)))
        if card.saturation_group_id in owned:
            s.apply(card.id, "up")
        elif sim > 0.35:
            s.apply(card.id, "right")
        elif sim < -0.15:
            s.apply(card.id, "left")
        else:
            s.apply(card.id, "down")
        n += 1
        if n > 12:  # skyddsnät mot oändlig loop
            break
    return s, n


def naive_top3(catalog, t, owned, budget=(100, 1000)):
    """Bästa 3 efter ren skalärprodukt — ignorerar mättnad/boost/risk."""
    cand = [p for p in catalog
            if p.price_max >= budget[0] and p.price_min <= budget[1] and not p.is_standalone_upgrade]
    score = lambda p: float(np.dot(t, np.asarray(p.interest))) / _clean(np.linalg.norm(p.interest))
    return sorted(cand, key=score, reverse=True)[:3]


def random_top3(catalog, t, owned, budget=(100, 1000), rng=RNG):
    cand = [p for p in catalog
            if p.price_max >= budget[0] and p.price_min <= budget[1]]
    idx = rng.choice(len(cand), size=min(3, len(cand)), replace=False)
    return [cand[i] for i in idx]


def mean_true(products, t, owned):
    return float(np.mean([true_val(p, t, owned) for p in products])) if products else -2.0


class TestSimulation:
    def test_all_receivers_converge_within_max_sweeps(self):
        for _ in range(N_RECEIVERS):
            t = true_taste(RNG)
            owned = owned_sim(t, CATALOG)
            s, n = simulate(CATALOG, t, owned)
            assert n <= HYPER.max_sweeps, "konvergerade inte inom 10 svep"

    def test_mean_sweeps_in_6_to_10(self):
        ns = []
        for _ in range(N_RECEIVERS):
            t = true_taste(RNG); owned = owned_sim(t, CATALOG)
            _, n = simulate(CATALOG, t, owned)
            ns.append(n)
        m = float(np.mean(ns))
        assert 6.0 <= m <= 10.0, f"medelantal svep {m:.1f} utanför [6,10]"

    def test_surplus_beats_random_and_naive(self):
        ours_r, naive_r, rand_r = [], [], []
        for _ in range(N_RECEIVERS):
            t = true_taste(RNG); owned = owned_sim(t, CATALOG)
            s, _ = simulate(CATALOG, t, owned)
            recs = [CATALOG[int(r["id"][1:])] for r in s.results()]
            ours_r.append(mean_true(recs, t, owned))
            naive_r.append(mean_true(naive_top3(CATALOG, t, owned), t, owned))
            rand_r.append(mean_true(random_top3(CATALOG, t, owned), t, owned))
        ours, naive, rand = map(np.mean, (ours_r, naive_r, rand_r))
        # säkerhetsventilen ger oss fler kandidater -> minst 3 varor
        print(f"\n  vi={ours:.3f}  naive={naive:.3f}  slump={rand:.3f}")
        assert ours > rand + 0.15, f"vår surplus {ours:.3f} inte > slump {rand:.3f}"
        assert ours > naive + 0.10, f"vår surplus {ours:.3f} inte > naive {naive:.3f}"