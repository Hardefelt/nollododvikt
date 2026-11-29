"""Session-orkestrerare: aktiv inlärning, konvergens, fallback, omviktning.

Bindar belief-state + scoring + kandidatpool till ett konversationsflöde
(spec 3.5–3.6). Ren numpy/dataclass — ingen web/I/O.
"""
import numpy as np

from engine.belief import BeliefState
from engine.catalog_model import Archetype
from engine.constants import DIM_INDEX
from engine.hyper import HYPER
from engine.scoring import surplus, is_eligible, emotional_score


def choose_boost_key(active_superpowers, value_potential) -> str:
    """Nyckel för boost-mallen: aktiv superkraft annars max potential."""
    from engine.constants import SUPERPOWERS
    for k in active_superpowers:
        if k in SUPERPOWERS:
            return k
    keys = SUPERPOWERS
    best = int(np.argmax(value_potential))
    return keys[best]


class Session:
    def __init__(self, relation, budget_min, budget_max, superpowers, catalog):
        self.belief = BeliefState(relation)
        self.var0 = self.belief.var.copy()
        self.budget_min = float(budget_min)
        self.budget_max = float(budget_max)
        self.superpowers = list(superpowers or [])
        self.catalog = {p.id: p for p in catalog}
        # omviktning-parametrar (spec 3.6)
        self.dim_weights = np.ones(len(self.belief.mu))
        self.friktion_multi = 1.0
        self.passform_multi = 1.0
        self.seen = set()

    # ---------------------------------------------------------- Kandidatpool

    def candidates(self, budget_min=None, budget_max=None, exclude_owned=True):
        bmin = self.budget_min if budget_min is None else budget_min
        bmax = self.budget_max if budget_max is None else budget_max
        out = []
        for p in self.catalog.values():
            if p.price_max < bmin or p.price_min > bmax:
                continue
            if exclude_owned and not is_eligible(p, self.belief.owned_groups,
                                                 self.belief.confirmed_parents):
                continue
            out.append(p)
        return out

    def _softened_budget(self):
        cut = HYPER.empty_pool_budget_soften
        return (max(0.0, self.budget_min * (1 - cut)),
                self.budget_max * (1 + cut))

    # ------------------------------------------------------------ Aktiv inlärning

    def next_card(self, seen=None):
        seen = set(seen) if seen else set(self.seen)
        pool = [p for p in self.candidates() if p.id not in seen]
        if not pool:
            return None
        var = self.belief.var
        zs = [np.asarray(p.interest, dtype=float) for p in pool]
        info = np.array([float(np.sum(var * np.abs(z))) for z in zs])
        if seen:
            recent = [self.catalog[i] for i in seen if i in self.catalog]
            re_z = [np.asarray(r.interest, dtype=float) for r in recent]
            cos = np.array([
                float(np.mean([_cos(z, rz) for rz in re_z])) if re_z else 0.0
                for z in zs
            ])
            score = info - HYPER.diversity_penalty * cos
        else:
            score = info
        return pool[int(np.argmax(score))]

    # ------------------------------------------------------------ Interaktion

    def apply(self, card_id, direction):
        p = self.catalog[card_id]
        self.seen.add(card_id)
        z = np.asarray(p.interest, dtype=float)
        if direction == "right":
            self.belief.update_right(z)
        elif direction == "left":
            self.belief.update_left(z)
        elif direction == "down":
            self.belief.update_down(z)
        elif direction == "up":
            self.belief.update_up(p.parent_category_id, p.saturation_group_id)
        else:
            raise ValueError(f"okänd riktning: {direction}")
        return p

    # ------------------------------------------------------------ Konvergens

    def confidence(self) -> float:
        return float(1.0 - self.belief.var.sum() / self.var0.sum())

    def should_stop(self, n_sweeps) -> bool:
        if not self.candidates():
            return True  # tom pool -> säkerhetsventil (spec 3.5)
        if n_sweeps >= HYPER.max_sweeps:
            return True
        if n_sweeps >= HYPER.min_sweeps and self.confidence() >= HYPER.conf_threshold:
            return True
        return False

    # ------------------------------------------------------------ Resultat

    def results(self, top_n=3):
        pool = self.candidates()
        if len(pool) < 3:
            bmin, bmax = self._softened_budget()
            pool = self.candidates(budget_min=bmin, budget_max=bmax)
        scored = sorted(
            (self._score(p) for p in pool),
            key=lambda t: t[0], reverse=True,
        )
        out = []
        for s, p in scored[:top_n]:
            key = choose_boost_key(self.superpowers, p.value_potential)
            out.append({
                "id": p.id, "name": p.name, "emoji": p.emoji,
                "karnytta": p.karnytta, "price_mid": round(p.price_mid),
                "surplus": round(float(s), 3),
                "boost": p.boost_templates.get(key, ""),
            })
        return out

    def _score(self, p: Archetype):
        z = np.asarray(p.interest, dtype=float)
        s = surplus(
            self.belief.mu, self.belief.var, p, self.superpowers,
            self.belief.omega_emotion,
            dim_weights=self.dim_weights,
            friktion_multi=self.friktion_multi,
            passform_multi=self.passform_multi,
            risk_multiplier=self.belief.risk_multiplier,
        )
        return s, p

    # ------------------------------------------------------------ Omviktning

    def adjust(self, mode):
        if mode == "less_practical":
            self.dim_weights[DIM_INDEX["praktisk"]] *= HYPER.practical_weight_less
            self.friktion_multi *= HYPER.friktion_less
        elif mode == "lower_risk":
            self.belief.risk_multiplier *= HYPER.risk_raise
            self.friktion_multi *= HYPER.friktion_lower_risk
            self.passform_multi *= HYPER.risk_raise
        else:
            raise ValueError(f"okänd omviktning: {mode}")


def _cos(a, b):
    denom = np.linalg.norm(a) * np.linalg.norm(b)
    if denom == 0:
        return 0.0
    return float(np.dot(a, b) / denom)