"""Post hoc check on the ladder, added after the Part 3 results were seen.

On the ladder the solver finds no equilibrium for the plain threshold, so the plain-vs-best comparison there rests on
averages of the solver's last states. This repeats the main-setting comparison with learning drivers in place of the
solver, on the same evaluation loss draws and the same (k, v) the insurers had already chosen.

    .venv/bin/python -m src.mechanismDesignImplementation.part3_stackelberg_multiagent.ladder_learning_check
"""
from __future__ import annotations

from multiprocessing import Pool

import numpy as np
import pandas as pd

from ..shared import config as C
from ..shared.data import load, trip_scores, v_values
from ..shared.metrics import bootstrap_diff, error_harm, loss_draws
from ..shared.pricing import premiums
from ..shared.rules import option_scores
from ..shared.solver import _measure
from .run import learn, main_choice

SEEDS = 5


def draw_job(args):
    scorer, rule, k, lab, i = args
    d = load()
    P = trip_scores(scorer)
    v = v_values(P)[lab]
    delta = C.cost_delta(C.MAIN["cost"], d["natures"])
    bench = premiums(P.mean(1), "ladder")
    avail = loss_draws(len(P), C.N_TRIPS, C.MAIN["loss"], C.EVALUATION_SEED)[i]
    T, valid = option_scores(P, avail, rule, k, v)
    runs = []
    for seed in range(SEEDS):
        h, _ = learn(T, valid, delta, "ladder", 100 * i + seed)
        runs.append(_measure(h, T, valid, P, avail, rule, k, v, "ladder", delta, "strategic", bench))
    return {key: np.mean([r[key] for r in runs], axis=0) for key in runs[0]}


def main():
    chosen = pd.read_csv(C.PART3 / "insurer_choices.csv")
    rows = []
    with Pool(7) as pool:
        for scorer in C.SCORERS:
            arrays = {}
            for name, rule in (("plain_anticipating", "plain"), ("best", "best")):
                k, lab = main_choice(chosen, scorer, "ladder", name)
                res = pool.map(draw_job, [(scorer, rule, k, lab, i) for i in range(C.N_DRAWS)])
                E = np.mean([r["error"] for r in res], axis=0)
                Hs = np.sum([r["harm"] for r in res], axis=0)
                Hc = np.sum([r["affected"] for r in res], axis=0)
                arrays[name] = (E, Hs, Hc)
                err, harm = error_harm(arrays[name])
                rows.append({"scorer": scorer, "rule": name, "k": k, "v_label": lab, "pricing_error": err, "harm": harm,
                             "J": err + C.MAIN["w"] * harm,
                             "mean_h": float(np.mean([r["h"].mean() for r in res])),
                             "share_hiding": float(np.mean([r["hiding"].mean() for r in res])),
                             "hiding_cost": float(np.mean([r["hiding_cost"].mean() for r in res]))})
            diff, lo, hi = bootstrap_diff(arrays["plain_anticipating"], arrays["best"], C.MAIN["w"])
            rows[-1].update(plain_minus_best=diff, plain_minus_best_lo=lo, plain_minus_best_hi=hi)
            print(scorer, "done", flush=True)
    out = pd.DataFrame(rows)
    out.to_csv(C.PART3 / "ladder_learning_check.csv", index=False)
    print(out.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
