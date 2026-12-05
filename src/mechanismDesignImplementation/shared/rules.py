"""The reporting rules.

plain(k,v): mean of the submitted trips; if fewer than k, each empty slot up to k scores v.
best(k,v):  every submitted trip is capped at v, the submissions are padded with v, and the k lowest are averaged.
all-10 is best(10,1), which equals plain(10,1) for trip scores <= 1.
"""
from __future__ import annotations

import numpy as np

RULES = ["plain", "best"]


def option_scores(P, avail, rule, k, v):
    """T[i,h] = driver i's score after withholding the h worst available trips; valid[i,h] flags h <= available."""
    n, t = P.shape
    n_av = avail.sum(1)
    h = np.arange(t + 1)
    m = n_av[:, None] - h
    valid = m >= 0
    m = np.maximum(m, 0)
    raw = P if rule == "plain" else np.minimum(P, v)
    Q = np.sort(np.where(avail, raw, np.inf), axis=1)
    cs = np.concatenate([np.zeros((n, 1)), np.cumsum(np.where(np.isfinite(Q), Q, 0.0), axis=1)], axis=1)
    rows = np.arange(n)[:, None]
    if rule == "plain":
        total = cs[rows, m]
        T = np.where(m >= k, total / np.maximum(m, 1), (total + (k - m) * v) / k)
    elif rule == "best":
        j = np.minimum(m, k)
        T = (cs[rows, j] + (k - j) * v) / k
    else:
        raise ValueError(rule)
    return T, valid


def all_masks(t):
    return ((np.arange(2 ** t)[:, None] >> np.arange(t)) & 1).astype(bool)


def subset_scores(P, avail, rule, k, v, masks):
    """Score of every possible submission, computed without assuming that hiding the worst trips is best.
    Returns (scores[i, subset], valid[i, subset]); a subset is valid if it only uses available trips."""
    n, t = P.shape
    F = masks.astype(float)
    valid = (~avail).astype(float) @ F.T == 0
    if rule == "plain":
        total = np.where(avail, P, 0.0) @ F.T
        m = avail.astype(float) @ F.T
        S = np.where(m >= k, total / np.maximum(m, 1), (total + (k - m) * v) / k)
    else:
        cap = np.minimum(P, v)
        S = np.empty((n, len(masks)))
        for i in range(n):
            order = np.argsort(cap[i], kind="stable")
            M = masks[:, order] & avail[i, order]
            take = M & (np.cumsum(M, axis=1) <= k)
            j = take.sum(1)
            S[i] = (take @ cap[i, order] + (k - j) * v) / k
    return S, valid
