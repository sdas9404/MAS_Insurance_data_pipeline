"""Vectorised copies of the repo's two pricing schemes, able to price 'driver i changes score, others fixed'.

bonus_malus matches src.pricing.bonus_malus.compute_premiums (unrounded).
ladder matches src.pricing.bonus_malus_ladder (quintiles by rank, LADDER coefficients) when scores are distinct.
Tied scores (common when v caps trips) share the average coefficient of the tied ranks, instead of the repo's
tie-break by row order, which would be arbitrary here.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.pricing.bonus_malus_ladder import LADDER, assign_classes

from . import config as C

_cum = {}


def _ladder_cum(n):
    if n not in _cum:
        coef = assign_classes(pd.Series(np.arange(n, dtype=float))).map(LADDER).to_numpy()
        _cum[n] = np.concatenate([[0.0], np.cumsum(coef)])
    return _cum[n]


class Market:
    """Premiums given everyone's current score."""

    def __init__(self, scores, pricing):
        self.s = np.round(np.asarray(scores, float), 12)
        self.n = len(self.s)
        self.pricing = pricing
        if pricing == "bonus_malus":
            self.a = 1.0 + C.LAM * self.s
            self.sorted = np.sort(self.a)
            self.cs = np.concatenate([[0.0], np.cumsum(self.sorted)])
            self.total = self.s.sum()
        elif pricing == "ladder":
            self.sorted = np.sort(self.s)
        else:
            raise ValueError(pricing)

    def own(self, cand, idx=None):
        """cand[row, option]: premium of driver idx[row] if their score were cand and all others stayed."""
        idx = np.arange(self.n) if idx is None else np.asarray(idx)
        cand = np.round(np.asarray(cand, float), 12)
        s_i = self.s[idx][:, None]
        n = self.n
        if self.pricing == "bonus_malus":
            mean = (self.total - s_i + cand) / n
            x = C.LAM * mean
            lo = np.searchsorted(self.sorted, C.R_MIN + x, "left")
            hi = np.maximum(np.searchsorted(self.sorted, C.R_MAX + x, "right"), lo)
            total = C.R_MIN * lo + C.R_MAX * (n - hi) + (self.cs[hi] - self.cs[lo]) - x * (hi - lo)
            others = total - np.clip(self.a[idx][:, None] - x, C.R_MIN, C.R_MAX)
            mine = np.clip(1.0 + C.LAM * (cand - mean), C.R_MIN, C.R_MAX)
            return C.BASE_PREMIUM * mine / ((others + mine) / n)
        less = np.searchsorted(self.sorted, cand, "left") - (s_i < cand)
        upto = np.searchsorted(self.sorted, cand, "right") - (s_i <= cand)
        eq = upto - less
        cum = _ladder_cum(n)
        return C.BASE_PREMIUM * (cum[less + eq + 1] - cum[less]) / (eq + 1)

    def premiums(self):
        return self.own(self.s[:, None])[:, 0]


class LadderQueue:
    """Same ladder premiums as Market.own, kept up to date cheaply while drivers move one at a time."""

    def __init__(self, scores):
        self.s = np.round(np.asarray(scores, float), 12)
        self.sorted = np.sort(self.s)
        self.cum = _ladder_cum(len(self.s))

    def own_one(self, i, cand):
        others = np.delete(self.sorted, np.searchsorted(self.sorted, self.s[i]))
        cand = np.round(cand, 12)
        less = others.searchsorted(cand, "left")
        upto = others.searchsorted(cand, "right")
        self._others = others
        return C.BASE_PREMIUM * (self.cum[upto + 1] - self.cum[less]) / (upto - less + 1)

    def move(self, i, new):
        """Call after own_one(i, ...)."""
        new = np.round(new, 12)
        self.sorted = np.insert(self._others, self._others.searchsorted(new), new)
        self.s[i] = new


def premiums(scores, pricing):
    return Market(scores, pricing).premiums()
