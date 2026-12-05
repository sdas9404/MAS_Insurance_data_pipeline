"""Aggregation over loss draws, insurer objective, and a paired driver bootstrap."""
from __future__ import annotations

import numpy as np

from . import config as C
from .solver import outcome


def loss_draws(n, t, q, seed):
    if q == 0:
        return [np.ones((n, t), bool)]
    return [np.random.default_rng(seed + d).random((n, t)) >= q for d in range(C.N_DRAWS)]


def run_draws(P, draws, rule, k, v, pricing, delta, behaviour, bench):
    n = len(P)
    E, Hs, Hc = np.zeros(n), np.zeros(n), np.zeros(n)
    summ = {"mean_h": 0.0, "share_hiding": 0.0, "converged_share": 0.0, "honesty_penalty": 0.0, "hiding_cost": 0.0}
    for d, avail in enumerate(draws):
        o = outcome(P, avail, rule, k, v, pricing, delta, behaviour, bench, seed=d)
        E += o["error"] / len(draws)
        Hs += o["harm"]
        Hc += o["affected"]
        summ["mean_h"] += o["h"].mean() / len(draws)
        summ["share_hiding"] += o["hiding"].mean() / len(draws)
        summ["converged_share"] += float(o["converged"]) / len(draws)
        summ["honesty_penalty"] += o["honesty_penalty"].mean() / len(draws)
        summ["hiding_cost"] += o["hiding_cost"].mean() / len(draws)
    return (E, Hs, Hc), summ


def error_harm(a):
    E, Hs, Hc = a
    return float(E.mean()), float(Hs.sum() / Hc.sum()) if Hc.sum() else 0.0


def objective(a, w):
    e, h = error_harm(a)
    return e + w * h


def bootstrap_diff(a, b, w, seed=7):
    """95% interval of J(a) - J(b), resampling drivers (pairs kept together; premiums are not re-computed)."""
    n = len(a[0])
    idx = np.random.default_rng(seed).integers(0, n, (C.BOOTSTRAPS, n))

    def J(x):
        E, Hs, Hc = (v[idx] for v in x)
        c = Hc.sum(1)
        return E.mean(1) + w * np.divide(Hs.sum(1), c, out=np.zeros_like(c), where=c > 0)

    d = J(a) - J(b)
    return float(objective(a, w) - objective(b, w)), float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))
