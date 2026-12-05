"""Out-of-fold trip-level scorer, grouped by driver, nested tuning. Behaviour features only."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, roc_auc_score
from sklearn.model_selection import GridSearchCV, StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from . import config as C
from .data import FEATURES, load

REPEATS, OUTER, INNER, SEED = 5, 5, 3, 42


def spec(name):
    if name == "rf_shallow":
        est = RandomForestClassifier(n_estimators=100, max_depth=3, min_samples_leaf=50, max_features="sqrt", random_state=SEED)
        grid = {}
    elif name == "rf":
        est = RandomForestClassifier(n_estimators=100, random_state=SEED)
        grid = {"model__max_depth": [3, 6, None], "model__min_samples_leaf": [20, 50, 100],
                "model__max_features": ["sqrt", 0.5]}
    else:
        est = LogisticRegression(max_iter=5000, random_state=SEED)
        grid = {"model__C": np.logspace(-3, 2, 6).tolist()}
    pipe = Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler()), ("model", est)])
    return pipe, grid


def out_of_fold(name, X, y, groups):
    p = np.zeros(len(y))
    chosen = []
    for rep in range(REPEATS):
        outer = StratifiedGroupKFold(OUTER, shuffle=True, random_state=SEED + rep)
        for tr, te in outer.split(X, y, groups):
            assert not set(groups[tr]) & set(groups[te])
            pipe, grid = spec(name)
            inner = StratifiedGroupKFold(INNER, shuffle=True, random_state=SEED)
            gs = GridSearchCV(pipe, grid, cv=list(inner.split(X.iloc[tr], y[tr], groups[tr])), scoring="roc_auc", n_jobs=-1)
            gs.fit(X.iloc[tr], y[tr])
            p[te] += gs.predict_proba(X.iloc[te])[:, 1] / REPEATS
            chosen.append({"repeat": rep, **gs.best_params_})
    return p, chosen


def main():
    C.write_rules()
    C.SCORER_DIR.mkdir(parents=True, exist_ok=True)
    d = load()
    t = d["trips"]
    y = np.repeat(d["y"], C.N_TRIPS)
    groups = t.driver_id.to_numpy()
    out = t[["driver_id", "trip_id", "trip_index"]].copy()
    out["label_high"] = y
    metrics = {}
    for name in C.SCORERS:
        p, chosen = out_of_fold(name, d["X"], y, groups)
        out[f"score_{name}"] = p
        M = p.reshape(-1, C.N_TRIPS)
        s = M.mean(1)
        rng = np.random.default_rng(1)
        r = []
        for _ in range(500):
            i = rng.permutation(C.N_TRIPS)
            r.append(np.corrcoef(M[:, i[:5]].mean(1), M[:, i[5:]].mean(1))[0, 1])
        r = float(np.mean(r))
        metrics[name] = {
            "driver_accuracy": float(accuracy_score(d["y"], s >= 0.5)),
            "driver_roc_auc": float(roc_auc_score(d["y"], s)),
            "trip_roc_auc": float(roc_auc_score(y, p)),
            "split_half_r": r, "reliability_10_trips": 2 * r / (1 + r),
            "trip_score_percentiles": {str(q): float(np.percentile(p, q)) for q in (5, 50, 70, 80, 90, 95, 100)},
            "spearman_with_main_rf": float(spearmanr(s, d["rf_main"])[0]),
            "main_rf_accuracy_same_drivers": float(accuracy_score(d["y"], d["rf_main"] >= 0.5)),
        }
        pd.DataFrame(chosen).to_csv(C.SCORER_DIR / f"chosen_params_{name}.csv", index=False)
        print(name, json.dumps(metrics[name], indent=1), flush=True)
    out.to_csv(C.SCORER_DIR / "trip_scores.csv", index=False)
    (C.SCORER_DIR / "scorer_metrics.json").write_text(json.dumps(
        {"features": FEATURES, "repeats": REPEATS, "outer_folds": OUTER, "inner_folds": INNER, "scorers": metrics}, indent=2))


if __name__ == "__main__":
    main()
