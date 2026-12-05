import numpy as np
import pandas as pd

from src.mechanismDesignImplementation.shared import config as C
from src.mechanismDesignImplementation.shared.pricing import LadderQueue, Market, premiums
from src.mechanismDesignImplementation.shared.rules import all_masks, option_scores, subset_scores
from src.mechanismDesignImplementation.shared.solver import equilibrium
from src.pricing.bonus_malus import compute_premiums
from src.pricing.bonus_malus_ladder import LADDER, assign_classes


def repo(scores, pricing):
    s = pd.Series(scores)
    if pricing == "bonus_malus":
        return compute_premiums(s)["premium"].to_numpy()
    return (C.BASE_PREMIUM * assign_classes(s).map(LADDER)).to_numpy()


def test_pricing_matches_repo_for_own_score_changes():
    rng = np.random.default_rng(0)
    for spread in (0.5, 1.0):          # 1.0 pushes some drivers onto the bonus/malus limits
        s = rng.random(300) * spread
        for pricing in C.PRICINGS:
            assert np.allclose(premiums(s, pricing), repo(s, pricing), atol=0.006)
            mk = Market(s, pricing)
            for i in rng.integers(0, 300, 40):
                new = rng.random() * spread
                changed = s.copy()
                changed[i] = new
                assert abs(mk.own(np.array([[new]]), idx=[i])[0, 0] - repo(changed, pricing)[i]) < 0.006


def test_ladder_ties_share_coefficients_and_average_is_base():
    s = np.repeat([0.2, 0.4, 0.6], 100)
    p = premiums(s, "ladder")
    assert np.allclose(p.mean(), C.BASE_PREMIUM) and len(np.unique(p[:100].round(9))) == 1


def test_all10_equivalence_and_option_scores_match_subsets():
    rng = np.random.default_rng(1)
    P, avail = rng.random((20, 10)), rng.random((20, 10)) > 0.1
    a, va = option_scores(P, avail, "best", 10, 1.0)
    b, _ = option_scores(P, avail, "plain", 10, 1.0)
    assert np.allclose(a[:, 0], b[:, 0])
    assert np.allclose(a[:, 0], (np.where(avail, P, 1.0)).mean(1))
    masks = all_masks(10)
    for rule in ("plain", "best"):
        for k, v in [(5, 0.4), (7, 0.8), (10, 1.0)]:
            S, valid = subset_scores(P, avail, rule, k, v, masks)
            T, vh = option_scores(P, avail, rule, k, v)
            assert np.allclose(np.where(valid, S, np.inf).min(1), np.where(vh, T, np.inf).min(1))


def test_best_rule_never_penalises_an_extra_trip():
    rng = np.random.default_rng(2)
    masks = all_masks(10)
    for _ in range(20):
        P = rng.random((3, 10))
        k, v = int(rng.integers(5, 11)), float(rng.random())
        S, _ = subset_scores(P, np.ones((3, 10), bool), "best", k, v, masks)
        for bit in range(10):
            without = np.flatnonzero(~masks[:, bit])
            assert (S[:, without + (1 << bit)] <= S[:, without] + 1e-12).all()


def test_equilibrium_is_nash():
    rng = np.random.default_rng(3)
    P = rng.random((300, 10))
    T, valid = option_scores(P, np.ones((300, 10), bool), "plain", 6, 1.0)
    delta = np.full(300, 2.0)
    states, ok = equilibrium(T, valid, delta, "bonus_malus")
    assert ok
    h = states[0]
    mk = Market(T[np.arange(300), h], "bonus_malus")
    c = mk.own(T) + delta[:, None] * np.arange(11)
    assert (c[np.arange(300), h] - np.where(valid, c, np.inf).min(1) < 1e-6).all()


def test_ladder_queue_matches_market_while_drivers_move():
    rng = np.random.default_rng(4)
    s = np.round(rng.random(300), 2)          # many ties
    q = LadderQueue(s)
    for _ in range(200):
        i = int(rng.integers(300))
        cand = np.round(rng.random(5), 2)
        assert np.allclose(q.own_one(i, cand), Market(s, "ladder").own(cand[None, :], idx=[i])[0])
        s[i] = cand[0]
        q.move(i, cand[0])


def test_best_rule_with_free_hiding_equilibrium_is_submit_all():
    P = np.random.default_rng(5).random((300, 10))
    T, valid = option_scores(P, np.ones((300, 10), bool), "best", 7, 0.8)
    for pricing in C.PRICINGS:
        states, ok = equilibrium(T, valid, np.zeros(300), pricing)
        assert ok and (states[0] == 0).all()
