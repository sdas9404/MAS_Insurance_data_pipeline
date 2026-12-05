"""Part 1 (step 1): how big is the hiding problem?"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from ..shared import config as C
from ..shared.data import INGREDIENTS, ingredient_rates, load, trip_scores
from ..shared.pricing import Market, premiums
from ..shared.svgplot import bars, scatter

HIDE = [1, 2, 3, 4, 5]


def reliability(d):
    rng = np.random.default_rng(2)
    acc = {k: [] for k in INGREDIENTS + ["composite", "label_agreement"]}
    for _ in range(500):
        i = rng.permutation(C.N_TRIPS)
        a, b = ingredient_rates(d["sums"], i[:5]), ingredient_rates(d["sums"], i[5:])
        for k in INGREDIENTS:
            acc[k].append(a[k].corr(b[k], method="spearman"))
        ca, cb = a.rank(pct=True).mean(axis=1), b.rank(pct=True).mean(axis=1)
        acc["composite"].append(ca.corr(cb))
        acc["label_agreement"].append(((ca > ca.median()) == (cb > cb.median())).mean())
    rows = []
    for k, v in acc.items():
        r = float(np.mean(v))
        rows.append({"measure": k, "split_half": r, "reliability_10_trips": np.nan if k == "label_agreement" else 2 * r / (1 + r)})
    return pd.DataFrame(rows)


def held_out(d, M, splits, name):
    """Score from the first 7 positions of each split, judged against rates on the other 3."""
    acc = {}
    for i in splits:
        past = np.sort(M[:, i[:7]], axis=1)
        fut = ingredient_rates(d["sums"], i[7:])
        pct = fut.rank(pct=True)
        targets = {k: fut[k] for k in INGREDIENTS}
        targets["composite"] = pct.mean(axis=1)
        targets["composite_without_speeding"] = pct[["ttc", "headway", "harsh"]].mean(axis=1)
        for drop in range(4):
            s = pd.Series(past[:, :7 - drop].mean(1))
            for k, f in targets.items():
                acc.setdefault((k, drop), []).append(s.corr(f, method="spearman"))
    return [{"split": name, "target": k, "dropped_worst": drop, "spearman": float(np.mean(v))} for (k, drop), v in acc.items()]


def main():
    C.PART1.mkdir(parents=True, exist_ok=True)
    d = load()
    reliability(d).to_csv(C.PART1 / "label_reliability.csv", index=False)
    rng = np.random.default_rng(3)
    random_splits = [rng.permutation(C.N_TRIPS) for _ in range(300)]
    held, gain, all_hide, summary, per_driver = [], [], [], {}, []
    for scorer in C.SCORERS:
        M = trip_scores(scorer)
        for row in held_out(d, M, random_splits, "random_7_3") + held_out(d, M, [np.arange(C.N_TRIPS)], "first7_last3"):
            held.append({"scorer": scorer, **row})
        honest = M.mean(1)
        Q = np.sort(M, axis=1)
        within = M.std(axis=1, ddof=1)
        for pricing in C.PRICINGS:
            mk = Market(honest, pricing)
            bench = mk.premiums()
            for h in HIDE:
                new = Q[:, :C.N_TRIPS - h].mean(1)
                save = bench - mk.own(new[:, None])[:, 0]
                drop = honest - new
                gain.append({"scorer": scorer, "pricing": pricing, "hidden": h, "median_score_drop": np.median(drop),
                             "median_saving": np.median(save), "mean_saving": save.mean(), "p90_saving": np.quantile(save, .9),
                             "max_saving": save.max(), "share_saving_anything": (save > C.GAIN_TOL).mean(),
                             "share_saving_2pct": (save >= C.T1_THRESHOLD).mean()})
                change = premiums(new, pricing) - bench
                all_hide.append({"scorer": scorer, "pricing": pricing, "hidden": h, "median_change": np.median(change),
                                 "mean_change": change.mean(), "mean_abs_change": np.abs(change).mean(),
                                 "share_paying_less": (change < -C.GAIN_TOL).mean(), "share_paying_more": (change > C.GAIN_TOL).mean(),
                                 "spearman_change_vs_trip_variability": spearmanr(change, within)[0]})
                if h == 3:
                    per_driver.append(pd.DataFrame({"driver_id": d["drivers"], "scorer": scorer, "pricing": pricing,
                                                    "risk_nature": d["natures"], "label_high": d["y"], "honest_premium": bench,
                                                    "unilateral_saving_hide3": save, "change_if_all_hide3": change,
                                                    "trip_score_sd": within}))
    held, gain, all_hide = pd.DataFrame(held), pd.DataFrame(gain), pd.DataFrame(all_hide)
    per_driver = pd.concat(per_driver)
    held.to_csv(C.PART1 / "held_out_trips.csv", index=False)
    gain.to_csv(C.PART1 / "unilateral_hiding_gain.csv", index=False)
    all_hide.to_csv(C.PART1 / "everyone_hides.csv", index=False)
    per_driver.to_csv(C.PART1 / "per_driver_hide3.csv", index=False)
    for scorer in C.SCORERS:
        for pricing in C.PRICINGS:
            r = gain.query("scorer==@scorer and pricing==@pricing and hidden==3").iloc[0]
            summary[f"{scorer}/{pricing}"] = {"median_saving_hide3": r.median_saving, "p90_saving_hide3": r.p90_saving,
                                              "share_saving_2pct": r.share_saving_2pct,
                                              "T1_verdict": "minor for the median driver" if r.median_saving < C.T1_THRESHOLD else "material"}
    (C.PART1 / "summary.json").write_text(json.dumps(summary, indent=2))
    g = gain.query("scorer=='rf'")
    for stat, label, name in [("median_saving", "Median saving", "median"), ("p90_saving", "90th percentile saving", "p90")]:
        bars(C.PART1 / f"fig_saving_{name}.svg", f"{label} from hiding worst trips (others honest, random forest scorer)",
             "worst trips hidden", "premium saved (base 500)", HIDE,
             [("bonus-malus", g[g.pricing == "bonus_malus"][stat].tolist()), ("quintile ladder", g[g.pricing == "ladder"][stat].tolist())],
             ref=(C.T1_THRESHOLD, "2% of base premium") if name == "median" else None)
    x = per_driver.query("scorer=='rf' and pricing=='bonus_malus'")
    scatter(C.PART1 / "fig_everyone_hides3.svg", "If everyone hides 3 trips: who pays more or less (bonus-malus)",
            "within-driver spread of trip scores", "premium change", x.trip_score_sd.tolist(), x.change_if_all_hide3.tolist())
    print(json.dumps(summary, indent=2))
    print(gain.round(3).to_string())
    print(all_hide.round(3).to_string())
    print(pd.read_csv(C.PART1 / "label_reliability.csv").round(3).to_string())
    print(held.query("target in ['composite','speeding','composite_without_speeding']").pivot_table(index=["scorer", "split", "target"], columns="dropped_worst", values="spearman").round(3).to_string())


if __name__ == "__main__":
    main()
