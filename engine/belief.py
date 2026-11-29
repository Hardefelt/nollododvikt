"""Belief-state för NollDödvikt (spec 3.2, 3.3).

En faktoriserad Gaussisk skattning av mottagarens smak per interessedimension.
Ren numpy — temat; ingen web/I/O.
"""
import numpy as np

from engine.constants import N_DIMS, RELATION_BASE_VAR, OMEGA_EMOTION
from engine.hyper import HYPER


class BeliefState:
    def __init__(self, relation: str):
        self.mu = np.zeros(N_DIMS)                    # skattat intresse μ
        self.var = np.full(N_DIMS, RELATION_BASE_VAR[relation])  # osäkerhet σ²
        self.omega_emotion = OMEGA_EMOTION[relation]  # krav på emotionellt värde
        self.owned_groups = set()                     # mättnadsmängd R
        self.confirmed_parents = set()                # bekräftade kategorier C
        self.risk_multiplier = 1.0                    # justeras i steg 3

    def clamp(self):
        np.clip(self.mu, -1.0, 1.0, out=self.mu)
        np.clip(self.var, 0.05, 2.0, out=self.var)

    def _gain(self):
        return self.var / (self.var + HYPER.update_noise)

    def _confirm(self, target: np.ndarray, z: np.ndarray):
        g = self._gain()
        self.mu += g * (target - self.mu)
        self.var *= (1.0 - g)
        self.clamp()

    def update_right(self, z: np.ndarray):
        """Klockrent — bekräftar produktens intresseprofil."""
        self._confirm(+z, z)

    def update_left(self, z: np.ndarray):
        """Nej — motprofilen gäller."""
        self._confirm(-z, z)

    def update_down(self, z: np.ndarray):
        """Vet ej — vi blir osäkrare, μ orört."""
        self.var += HYPER.down_uncertainty_grow
        self.clamp()

    def update_up(self, parent: str, group: str):
        """Har redan — bekräftar kategorin, markerar mättnad, bump ∠intresse."""
        self.owned_groups.add(group)
        self.confirmed_parents.add(parent)
        self.mu += HYPER.up_interest_bump
        self.clamp()