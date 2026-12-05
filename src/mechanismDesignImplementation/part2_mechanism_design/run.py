"""Part 2 (step 2): does best-(k,v) remove the gain from hiding, and what does it cost?
Every one of the 2^10 submissions is priced for every driver; nothing assumes that hiding the worst trips is optimal."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from ..shared import config as C
from ..shared.data import load, trip_scores, v_values
from ..shared.pricing import Market, premiums
from ..shared.rules import all_masks, option_scores, subset_scores
from ..shared.svgplot import lines


def enumerate_gain(P, avail, rule, k, v, pricing, others, masks):
    """Largest premium saving of any submission over submitting everything available, per driver, others fixed."""
    S, valid = subset_scores(P, avail, rule, k, v, masks)
    mk = Market(others, pricing)
    prem = np.where(valid, mk.own(np.where(valid, S, 0.0)), np.inf)
    everything = (avail * (1 << np.arange(P.shape[1]))).sum(1)
    base = prem[np.arange(len(P)), everything]
    return base - prem.min(1), S, valid, prem


def main():
    C.PART2.mkdir(parents=True, exist_ok=True)
    d = load()
    masks = all_masks(C.N_TRIPS)
    n = len(d["drivers"])
    full = np.ones((n, C.N_TRIPS), bool)
    cert, checks = [], 0
    for scorer in C.SCORERS:
        P = trip_scores(scorer)
        vs = v_values(P)
        bench = {p: premiums(P.mean(1), p) for p in C.PRICINGS}
        rng = np.random.default_rng(11)
        lost = rng.random(P.shape) >= 0.10
        for k in C.K_GRID:
            for label, v in vs.items():
                for rule in ("best", "plain"):
                    T_full = option_scores(P, full, rule, k, v)[0]
                    profiles = {"others_submit_all": (full, T_full[:, 0])}
                    if rule == "best":
                        # others submit arbitrary subsets; and the same with 10% of trips lost
                        T_rand = T_full[np.arange(n), rng.integers(0, C.N_TRIPS + 1, n)]
                        profiles["others_random"] = (full, T_rand)
                        profiles["trips_lost_10pct"] = (lost, option_scores(P, lost, rule, k, v)[0][:, 0])
                    for pricing in C.PRICINGS:
                        for pname, (avail, others) in profiles.items():
                            gain, S, valid, prem = enumerate_gain(P, avail, rule, k, v, pricing, others, masks)
                            checks += int(valid.sum())
                            row = {"scorer": scorer, "pricing": pricing, "rule": rule, "k": k, "v_label": label, "v": v,
                                   "profile": pname, "max_gain": gain.max(), "median_gain": np.median(gain),
                                   "mean_gain": gain.mean(), "share_gaining": (gain > C.GAIN_TOL).mean()}
                            if pname == "others_submit_all":
                                T, vh = option_scores(P, avail, rule, k, v)
                                by_h = np.where(vh, Market(others, pricing).own(T), np.inf).min(1)
                                row["shortcut_error"] = float(np.abs(by_h - prem.min(1)).max())
                                row["pricing_error_if_all_submit"] = float(np.abs(premiums(T[:, 0], pricing) - bench[pricing]).mean())
                            cert.append(row)
        print(scorer, "done", flush=True)
    cert = pd.DataFrame(cert)
    cert.to_csv(C.PART2 / "enumeration_certificate.csv", index=False)
    best, plain = cert[cert.rule == "best"], cert[cert.rule == "plain"]
    summary = {
        "submissions_priced": checks,
        "best_rule_max_gain": float(best.max_gain.max()),
        "T2_verdict": "passes" if best.max_gain.max() <= C.GAIN_TOL else "FAILS",
        "plain_shortcut_max_error": float(cert.shortcut_error.max()),
        "plain_rule_cells_with_gain": int((plain.max_gain > C.GAIN_TOL).sum()),
        "plain_rule_cells": int(len(plain)),
        "plain_rule_strict_cells": plain[plain.max_gain <= C.GAIN_TOL][["scorer", "pricing", "k", "v_label"]].to_dict("records"),
    }
    (C.PART2 / "summary.json").write_text(json.dumps(summary, indent=2))
    base = cert.query("scorer=='rf' and profile=='others_submit_all' and pricing=='bonus_malus'")
    lines(C.PART2 / "fig_gain_plain_vs_best.svg", "Mean gain from hiding, v = 1 (bonus-malus, random forest scorer)",
          "minimum number of trips k", "premium saved (base 500)", C.K_GRID,
          [("plain threshold", base.query("rule=='plain' and v_label=='one'").sort_values("k").mean_gain.tolist()),
           ("best-(k,v)", base.query("rule=='best' and v_label=='one'").sort_values("k").mean_gain.abs().tolist())])
    b = base.query("rule=='best'")
    lines(C.PART2 / "fig_cost_of_truthfulness.svg", "Pricing error of best-(k,v) when everyone submits everything",
          "minimum number of trips k", "mean |premium - all-10 premium|", C.K_GRID,
          [(f"v = {lab}", b[b.v_label == lab].sort_values("k").pricing_error_if_all_submit.tolist()) for lab in ("p70", "p90", "one")])
    b.pivot_table(index="k", columns="v_label", values="pricing_error_if_all_submit")[C.V_LABELS].to_csv(C.PART2 / "cost_of_truthfulness_rf_bonus_malus.csv")
    print(json.dumps({k: v for k, v in summary.items() if k != "plain_rule_strict_cells"}, indent=2))
    show = cert.query("profile=='others_submit_all' and v_label in ['p70','p90','one'] and k in [5,7,9,10]")
    print(show[["scorer", "pricing", "rule", "k", "v_label", "max_gain", "median_gain", "share_gaining", "pricing_error_if_all_submit"]].round(2).to_string())


if __name__ == "__main__":
    main()
