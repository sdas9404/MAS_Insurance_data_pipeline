"""Follower behaviour: honest, iterated best response (equilibrium), and one-draw outcome measures."""
from __future__ import annotations

import numpy as np

from .pricing import LadderQueue, Market
from .rules import option_scores

TOL = 1e-9


def _costs(prem, delta, valid, h):
    c = np.round(prem + delta[:, None] * h[None, :], 9)
    return np.where(valid, c, np.inf)


def _sweep(h, T, valid, delta, pricing, rng, queue):
    """One pass in random order, each driver best-responding to the latest choices of the others."""
    n, m = T.shape
    rows, hs = np.arange(n), np.arange(m)
    changed = False
    for i in rng.permutation(n):
        if pricing == "ladder":
            prem = queue.own_one(i, T[i])
        else:
            prem = Market(T[rows, h], pricing).own(T[i:i + 1], idx=[i])[0]
        c = np.where(valid[i], np.round(prem + delta[i] * hs, 9), np.inf)
        b = int(c.argmin())
        if c[h[i]] - c[b] > TOL or (b < h[i] and abs(c[h[i]] - c[b]) <= TOL):
            h[i] = b
            changed = True
        if pricing == "ladder":
            queue.move(i, T[i, h[i]])
    return changed


def equilibrium(T, valid, delta, pricing, seed=0, sync_rounds=15, damped_rounds=25, sweeps=6, snapshots=4):
    """Each driver picks h minimising premium + delta*h given the others. Ties go to the smallest h.
    Simultaneous updates first, then randomly damped updates, then one driver at a time.
    Returns (states, converged). If converged, states is [h] and h is a pure Nash equilibrium.
    If not, no equilibrium was found and states holds the choices after each of the last `snapshots` passes,
    over which outcomes are averaged."""
    n, m = T.shape
    rows, hs = np.arange(n), np.arange(m)
    rng = np.random.default_rng(seed)
    h = np.zeros(n, int)
    for it in range(sync_rounds + damped_rounds):
        mk = Market(T[rows, h], pricing)
        c = _costs(mk.own(T), delta, valid, hs)
        best = c.argmin(1)
        move = c[rows, h] - c[rows, best] > TOL
        move |= (~move) & (best < h) & (np.abs(c[rows, h] - c[rows, best]) <= TOL)
        if not move.any():
            return [h], True
        if it >= sync_rounds:
            move &= rng.random(n) < 0.3
        h = np.where(move, best, h)
    queue = LadderQueue(T[rows, h]) if pricing == "ladder" else None
    for _ in range(sweeps):
        if not _sweep(h, T, valid, delta, pricing, rng, queue):
            return [h], True
    states = []
    for _ in range(snapshots):
        if not _sweep(h, T, valid, delta, pricing, rng, queue):
            return [h], True
        states.append(h.copy())
    return states, False


def outcome(P, avail, rule, k, v, pricing, delta, behaviour, bench, seed=0):
    """One loss draw. Returns per-driver error and harm, plus behaviour summaries.
    When no equilibrium is found, every quantity is the average over the solver's last states."""
    n = len(P)
    T, valid = option_scores(P, avail, rule, k, v)
    if behaviour == "honest":
        states, converged = [np.zeros(n, int)], True
    else:
        states, converged = equilibrium(T, valid, delta, pricing, seed=seed)
    parts = [_measure(h, T, valid, P, avail, rule, k, v, pricing, delta, behaviour, bench) for h in states]
    out = {key: np.mean([p[key] for p in parts], axis=0) for key in parts[0]}
    out["converged"] = converged
    return out


def _measure(h, T, valid, P, avail, rule, k, v, pricing, delta, behaviour, bench):
    n = len(P)
    rows = np.arange(n)
    mk = Market(T[rows, h], pricing)
    prem = mk.premiums()
    lost = avail.shape[1] - avail.sum(1)
    harm = np.zeros(n)
    if lost.any():
        T0, valid0 = option_scores(P, np.ones_like(avail), rule, k, v)
        p0 = mk.own(T0)
        if behaviour == "honest":
            cf = p0[:, 0]
        else:
            cf = p0[rows, _costs(p0, delta, valid0, np.arange(T0.shape[1])).argmin(1)]
        harm = np.where(lost > 0, np.maximum(prem - cf, 0.0), 0.0)
    honest_prem = mk.own(T[:, :1])[:, 0]
    return {"h": h.astype(float), "premium": prem, "score": T[rows, h], "error": np.abs(prem - bench), "harm": harm,
            "affected": (lost > 0).astype(float), "hiding": (h > 0).astype(float),
            "honesty_penalty": honest_prem - prem, "hiding_cost": np.maximum(delta, 0) * h}
