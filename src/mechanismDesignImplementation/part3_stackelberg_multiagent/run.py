"""Part 3 (steps 3 and 4): the insurer as Stackelberg leader, learning drivers, participation, held-out check."""
from __future__ import annotations

import json
from multiprocessing import Pool

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from ..shared import config as C
from ..shared.data import INGREDIENTS, ingredient_rates, load, trip_scores, v_values
from ..shared.metrics import bootstrap_diff, error_harm, loss_draws, objective, run_draws
from ..shared.pricing import Market, premiums
from ..shared.rules import option_scores
from ..shared.solver import equilibrium
from ..shared.svgplot import bars, lines

GRID = [(k, lab) for k in C.K_GRID for lab in C.V_LABELS]
ALL10 = (10, "one")


def strictness(cell):
    return (cell[0], C.V_LABELS.index(cell[1]))


def job(args):
    """One scorer x pricing x cost setting x loss rate: run the whole (k,v) grid, then let each insurer choose."""
    scorer, pricing, cost, q = args
    d = load()
    P = trip_scores(scorer)
    vs = v_values(P)
    n, t = P.shape
    delta = C.cost_delta(cost, d["natures"])
    bench = premiums(P.mean(1), pricing)
    sel, ev = loss_draws(n, t, q, C.SELECTION_SEED), loss_draws(n, t, q, C.EVALUATION_SEED)

    grid, S_sel, S_ev, summ = [], {}, {}, {}
    for k, lab in GRID:
        for rule, behaviour in (("plain", "strategic"), ("best", "strategic"), ("plain", "honest")):
            key = (rule, behaviour, k, lab)
            S_sel[key], _ = run_draws(P, sel, rule, k, vs[lab], pricing, delta, behaviour, bench)
            row = {"scorer": scorer, "pricing": pricing, "cost": cost, "loss": q, "rule": rule, "behaviour": behaviour,
                   "k": k, "v_label": lab, "v": vs[lab]}
            row["selection_error"], row["selection_harm"] = error_harm(S_sel[key])
            if behaviour == "strategic":
                S_ev[key], summ[key] = run_draws(P, ev, rule, k, vs[lab], pricing, delta, behaviour, bench)
                row["evaluation_error"], row["evaluation_harm"] = error_harm(S_ev[key])
                row.update(summ[key])
            grid.append(row)

    chosen = []
    for w in C.W_GRID:
        def pick(rule, behaviour):
            J = {c: objective(S_sel[(rule, behaviour, *c)], w) for c in GRID}
            low = min(J.values())
            tied = sorted([c for c in GRID if J[c] <= low + 1e-9], key=strictness, reverse=True)
            return tied

        picks = {"all10": [ALL10], "plain_anticipating": pick("plain", "strategic")[:1],
                 "plain_naive": pick("plain", "honest"), "best": pick("best", "strategic")[:1]}
        arrays, info = {}, {}
        for name, cells in picks.items():
            rule = "best" if name in ("best", "all10") else "plain"
            keys = [(rule, "strategic", *c) for c in cells]
            arrays[name] = tuple(np.mean([S_ev[x][i] for x in keys], axis=0) for i in range(3))
            info[name] = {m: float(np.mean([summ[x][m] for x in keys])) for m in summ[keys[0]]}
            info[name].update(k=cells[0][0], v_label=cells[0][1], v=vs[cells[0][1]], tied_cells=len(cells))
        three = ["all10", "plain_anticipating", "best"]
        J = {name: objective(arrays[name], w) for name in arrays}
        winner = min(three, key=J.get)
        for name in picks:
            err, harm = error_harm(arrays[name])
            row = {"scorer": scorer, "pricing": pricing, "cost": cost, "loss": q, "w": w, "rule": name, **info[name],
                   "J": J[name], "pricing_error": err, "harm": harm}
            if name in three:
                diff, lo, hi = bootstrap_diff(arrays[name], arrays[winner], w)
                row.update(minus_winner=diff, minus_winner_lo=lo, minus_winner_hi=hi,
                           verdict="lowest J" if name == winner else ("indistinguishable from lowest" if lo <= 0 else "worse"))
            if name == "plain_anticipating" and q > 0:
                diff, lo, hi = bootstrap_diff(arrays["plain_naive"], arrays[name], w)
                row.update(anticipation_value=diff, anticipation_lo=lo, anticipation_hi=hi)
            if name == "best":
                diff, lo, hi = bootstrap_diff(arrays["plain_anticipating"], arrays[name], w)
                row.update(plain_minus_best=diff, plain_minus_best_lo=lo, plain_minus_best_hi=hi)
            chosen.append(row)
    return grid, chosen


def main_choice(chosen, scorer, pricing, rule):
    m = C.MAIN
    r = chosen[(chosen.scorer == scorer) & (chosen.pricing == pricing) & (chosen.cost == m["cost"]) &
               (chosen.loss == m["loss"]) & (chosen.w == m["w"]) & (chosen.rule == rule)].iloc[0]
    return int(r.k), r.v_label


# ---- step 4: learning drivers -------------------------------------------------------------------------------
def learn(T, valid, delta, pricing, seed):
    """Each driver keeps a running payoff estimate per h and mostly picks the best one (epsilon-greedy).
    Nobody sees the pricing rule or other drivers; each only sees their own premium."""
    n, m = T.shape
    rows = np.arange(n)
    rng = np.random.default_rng(seed)
    Q = np.zeros((n, m))
    tour = rng.permuted(np.tile(np.arange(m), (n, 1)), axis=1)
    hist = np.zeros(C.LEARN_ROUNDS)
    decay = (C.LEARN_EPS_END / C.LEARN_EPS_START) ** (1 / (C.LEARN_ROUNDS - m))
    eps = C.LEARN_EPS_START
    for r in range(C.LEARN_ROUNDS):
        if r < m:
            h = tour[:, r]
        else:
            greedy = np.where(valid, Q, -np.inf).argmax(1)
            h = np.where(rng.random(n) < eps, rng.integers(0, m, n), greedy)
            eps *= decay
        reward = -(Market(T[rows, h], pricing).premiums() + delta * h)
        if r < m:
            Q[rows, h] = reward
        else:
            Q[rows, h] += C.LEARN_ALPHA * (reward - Q[rows, h])
        hist[r] = h.mean()
    return np.where(valid, Q, -np.inf).argmax(1), hist


def learning_job(args):
    scorer, pricing, cost, tag, rule, k, lab = args
    d = load()
    P = trip_scores(scorer)
    v = v_values(P)[lab]
    delta = C.cost_delta(cost, d["natures"])
    T, valid = option_scores(P, np.ones(P.shape, bool), rule, k, v)
    rows = np.arange(len(P))
    bench = premiums(P.mean(1), pricing)
    res, curves = [], []
    for seed in range(C.LEARN_SEEDS):
        h, hist = learn(T, valid, delta, pricing, seed)
        mk = Market(T[rows, h], pricing)
        c = mk.own(T) + delta[:, None] * np.arange(T.shape[1])
        res.append({"learned_mean_h": h.mean(), "learned_share_hiding": (h > 0).mean(),
                    "explore_mean_h_last300": hist[-300:].mean(), "pricing_error": np.abs(mk.premiums() - bench).mean(),
                    "hiding_cost": (np.maximum(delta, 0) * h).mean(),
                    "mean_regret": (c[rows, h] - np.where(valid, c, np.inf).min(1)).mean()})
        curves.append(hist.reshape(30, -1).mean(1))
    states, ok = equilibrium(T, valid, delta, pricing)
    out = {"scorer": scorer, "pricing": pricing, "cost": cost, "pair": tag, "rule": rule, "k": k, "v_label": lab,
           **pd.DataFrame(res).mean().to_dict(), "learned_mean_h_sd": float(pd.DataFrame(res).learned_mean_h.std()),
           "equilibrium_mean_h": np.mean(states), "equilibrium_share_hiding": np.mean([h > 0 for h in states]), "equilibrium_found": ok,
           "equilibrium_pricing_error": np.mean([np.abs(Market(T[rows, h], pricing).premiums() - bench).mean() for h in states])}
    return out, {"scorer": scorer, "pricing": pricing, "cost": cost, "pair": tag, "rule": rule, "curve": np.mean(curves, 0).tolist()}


# ---- held-out trips for the chosen rules --------------------------------------------------------------------
def held_out(d, chosen):
    rng = np.random.default_rng(3)
    random_splits = [rng.permutation(C.N_TRIPS) for _ in range(300)]
    delta = C.cost_delta(C.MAIN["cost"], d["natures"])
    out = []
    for scorer in C.SCORERS:
        P = trip_scores(scorer)
        vs = v_values(P)
        for pricing in C.PRICINGS:
            for name in ("all10", "plain_anticipating", "plain_naive", "best"):
                k, lab = main_choice(chosen, scorer, pricing, name)
                rule = "best" if name in ("all10", "best") else "plain"
                for split, splits in (("random_7_3", random_splits), ("first7_last3", [np.arange(C.N_TRIPS)])):
                    acc = {}
                    for i in splits:
                        past = P[:, i[:7]]
                        T, valid = option_scores(past, np.ones(past.shape, bool), rule, k - 3, vs[lab])
                        states, _ = equilibrium(T, valid, delta, pricing)
                        prem = pd.Series(np.mean([Market(T[np.arange(len(P)), h], pricing).premiums() for h in states], axis=0))
                        fut = ingredient_rates(d["sums"], i[7:])
                        targets = {"composite": fut.rank(pct=True).mean(axis=1), "speeding": fut.speeding,
                                   "composite_without_speeding": fut.rank(pct=True)[["ttc", "headway", "harsh"]].mean(axis=1)}
                        for t, f in targets.items():
                            acc.setdefault(t, []).append(spearmanr(prem, f)[0])
                    for t, v in acc.items():
                        out.append({"scorer": scorer, "pricing": pricing, "rule": name, "k_of_10": k, "k_used_on_7": k - 3,
                                    "v_label": lab, "split": split, "target": t, "spearman": float(np.mean(v))})
    return pd.DataFrame(out)


def main():
    C.PART3.mkdir(parents=True, exist_ok=True)
    d = load()
    jobs = [(s, p, c, q) for s in C.SCORERS for p in C.PRICINGS for c in C.COST_SETTINGS for q in C.LOSS_RATES]
    with Pool(7) as pool:
        results = []
        for i, r in enumerate(pool.imap(job, jobs), 1):
            results.append(r)
            if i % 8 == 0:
                print(f"{i}/{len(jobs)} grid jobs", flush=True)
    grid = pd.DataFrame([x for g, _ in results for x in g])
    chosen = pd.DataFrame([x for _, c in results for x in c])
    grid.to_csv(C.PART3 / "grid_all_k_v.csv", index=False)
    chosen.to_csv(C.PART3 / "insurer_choices.csv", index=False)
    print("grid done", flush=True)

    lj = []
    for scorer in C.SCORERS:
        for pricing in C.PRICINGS:
            pairs = {"anticipating_choice": main_choice(chosen, scorer, pricing, "plain_anticipating"),
                     "naive_choice": main_choice(chosen, scorer, pricing, "plain_naive"),
                     "lenient_reference": (7, "one")}
            for cost in ("nature_x0", "nature_x1"):
                for tag, (k, lab) in pairs.items():
                    for rule in ("plain", "best"):
                        lj.append((scorer, pricing, cost, tag, rule, k, lab))
    with Pool(7) as pool:
        lr = pool.map(learning_job, lj)
    learning = pd.DataFrame([a for a, _ in lr])
    learning.to_csv(C.PART3 / "learning_drivers.csv", index=False)
    (C.PART3 / "learning_curves.json").write_text(json.dumps([b for _, b in lr]))
    print("learning done", flush=True)

    held_out(d, chosen).to_csv(C.PART3 / "held_out_chosen_rules.csv", index=False)

    # participation: who would rather take a flat outside price (one-off count, nobody actually leaves)
    part = []
    delta = C.cost_delta(C.MAIN["cost"], d["natures"])
    for scorer in C.SCORERS:
        P = trip_scores(scorer)
        vs = v_values(P)
        for pricing in C.PRICINGS:
            for name in ("all10", "plain_anticipating", "plain_naive", "best"):
                k, lab = main_choice(chosen, scorer, pricing, name)
                rule = "best" if name in ("all10", "best") else "plain"
                draws = loss_draws(len(P), C.N_TRIPS, C.MAIN["loss"], C.EVALUATION_SEED)
                shares = {o: [] for o in C.OUTSIDE_PRICES}
                for i, avail in enumerate(draws):
                    T, valid = option_scores(P, avail, rule, k, vs[lab])
                    states, _ = equilibrium(T, valid, delta, pricing, seed=i)
                    totals = [Market(T[np.arange(len(P)), h], pricing).premiums() + np.maximum(delta, 0) * h for h in states]
                    for o in shares:
                        shares[o].append(np.mean([(t > o + 1e-9).mean() for t in totals]))
                part.append({"scorer": scorer, "pricing": pricing, "rule": name,
                             **{f"share_preferring_outside_{int(o)}": float(np.mean(s)) for o, s in shares.items()}})
    pd.DataFrame(part).to_csv(C.PART3 / "participation.csv", index=False)

    # figures for the main setting
    names = {"all10": "all 10", "plain_anticipating": "plain threshold", "best": "best-(k,v)"}
    for pricing in C.PRICINGS:
        m = chosen[(chosen.scorer == "rf") & (chosen.pricing == pricing) & (chosen.cost == "nature_x1") & (chosen.w == 1.0)]
        lines(C.PART3 / f"fig_J_by_loss_{pricing}.svg", f"Insurer objective on evaluation draws ({pricing}, w = 1)",
              "share of trips innocently lost", "J = error + w x harm (lower is better)", [f"{int(q * 100)}%" for q in C.LOSS_RATES],
              [(label, m[m.rule == r].sort_values("loss").J.tolist()) for r, label in names.items()])
    l = learning[(learning.scorer == "rf") & (learning.pricing == "ladder") & (learning.cost == "nature_x0")]
    tags = ["anticipating_choice", "naive_choice", "lenient_reference"]
    bars(C.PART3 / "fig_learning_ladder_free_hiding.svg", "Learning drivers on the ladder, free hiding (random forest)",
         "(k, v) pair", "trips hidden per driver after learning", ["anticipating", "naive", "k=7, v=1"],
         [("plain threshold", [l[(l.pair == t) & (l.rule == "plain")].learned_mean_h.iloc[0] for t in tags]),
          ("best-(k,v)", [l[(l.pair == t) & (l.rule == "best")].learned_mean_h.iloc[0] for t in tags])], fmt="{:.2f}")


if __name__ == "__main__":
    main()
