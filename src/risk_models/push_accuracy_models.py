"""Push accuracy: three best models (logistic regression, RBF SVM, random forest) plus a soft-vote ensemble.

Steps
    1. Label reliability: split-half agreement of the composite label (odd vs even trips), and
       accuracy of the untuned 13-feature logistic regression by distance from the median.
    2. Behaviour-only feature pool (17 features). Exposure-weighted driver means plus driver
       consistency (SD across trips). Label ingredients and traffic/route context are excluded and
       asserted absent.
    3. Four variants, each nested-CV evaluated:
         driver_kgrid  driver-level rows (300), SelectKBest k in {8, 10, 13, 17} tuned in the inner loop
         driver_k8     driver-level rows, fixed k = 8
         trip_kgrid    trip-level rows (3,000), StratifiedGroupKFold on driver_id, k in the inner grid
         trip_k8       trip-level rows, fixed k = 8
       Trip-level models average trip probabilities per driver before scoring accuracy.
    4. Scores are accuracy, balanced accuracy and ROC-AUC per outer fold, at driver level.

Honesty notes
    Every variant is reported. The three models were chosen from the earlier tuned run by fold-mean
    ROC-AUC (LR 0.675, SVM 0.663, RF 0.661; GB 0.641). All variants reuse the same 300 drivers, so the
    best variant is optimistically biased. SVM uses a sigmoid of its decision function as its score
    (no Platt scaling), so the ensemble averages probabilities with that score.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, balanced_accuracy_score, roc_auc_score
from sklearn.model_selection import GridSearchCV, RepeatedStratifiedKFold, StratifiedGroupKFold, StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

sys.path.insert(0, str(Path(__file__).resolve().parent))
from driver_risk_models import OUT, TRIPS, build_driver_table, make_label  # noqa: E402

SEED = 42
PUSH_OUT = OUT / "push"
RATE_COLS = ["ttc_low_fraction", "short_headway_fraction", "harsh_kinematic_per_km", "above_limit_fraction"]

# Trip mean -> its own sample count, used as the exposure weight when averaging across trips.
WEIGHT_FOR = {
    "speed_mps_mean": "speed_mps_sample_count",
    "median_speed_mps": "speed_mps_sample_count",
    "p95_speed_mps": "speed_mps_sample_count",
    "accel_mps2_mean": "accel_mps2_sample_count",
    "positive_accel_mps2_mean": "positive_accel_mps2_sample_count",
    "braking_mps2_mean": "braking_mps2_sample_count",
    "jerk_mps3_mean": "jerk_mps3_sample_count",
    "abs_jerk_mps3_mean": "abs_jerk_mps3_sample_count",
    "time_headway_s_mean": "time_headway_s_sample_count",
    "relative_speed_mps_mean": "relative_speed_mps_sample_count",
}
SD_COLS = ["speed_mps_mean", "braking_mps2_mean", "abs_jerk_mps3_mean", "time_headway_s_mean", "relative_speed_mps_mean"]
POOL = list(WEIGHT_FOR) + ["speed_mps_max", "lane_changes_per_km"] + [f"sd_{c}" for c in SD_COLS]

# Label ingredients and traffic/route context, which must not enter the pool.
FORBIDDEN = {
    "braking_mps2_max", "accel_mps2_min", "accel_mps2_max", "positive_accel_mps2_max",
    "speed_to_lane_limit_ratio_mean", "speed_excess_ratio_mean", "distance_weighted_speed_ratio",
    "allowed_speed_mps_mean", "longitudinal_ttc_s_mean", "log_min_ttc", "time_headway_s_min",
    "event_harsh_acceleration_count", "event_hard_braking_count", "event_simulator_limit_exceedance_count",
    "low_ttc_true_samples", "short_headway_true_samples", "above_lane_limit_true_samples",
    "leader_speed_mps_mean", "leader_presence_fraction", "lane_position_m_mean",
    "time_loss_ratio", "waiting_ratio", "avg_speed_route_mps", "is_stopped_fraction",
}

VARIANTS = [
    ("driver_kgrid", "driver", [8, 10, 13, 17]),
    ("driver_k8", "driver", [8]),
    ("trip_kgrid", "trip", [8, 10, 13, 17]),
    ("trip_k8", "trip", [8]),
]


def weighted_mean(trips: pd.DataFrame, col: str, wcol: str) -> pd.Series:
    v = trips[col].astype(float)
    w = trips[wcol].astype(float).fillna(0.0).where(v.notna(), 0.0)
    num = (v.fillna(0.0) * w).groupby(trips["driver_id"]).sum()
    den = w.groupby(trips["driver_id"]).sum()
    return num / den.replace(0.0, np.nan)


def driver_frame(trips: pd.DataFrame) -> pd.DataFrame:
    g = trips.groupby("driver_id")
    out = {c: weighted_mean(trips, c, wc) for c, wc in WEIGHT_FOR.items()}
    out["speed_mps_max"] = g["speed_mps_max"].max()
    sums = g[["event_lane_change_count", "exposed_km"]].sum()
    out["lane_changes_per_km"] = sums["event_lane_change_count"] / sums["exposed_km"]
    for c in SD_COLS:
        out[f"sd_{c}"] = g[c].std(ddof=1)
    return pd.DataFrame(out)[POOL].astype(float)


def trip_frame(trips: pd.DataFrame) -> pd.DataFrame:
    driver_sd = driver_frame(trips)[[f"sd_{c}" for c in SD_COLS]]
    out = pd.DataFrame(index=trips.index)
    for c in WEIGHT_FOR:
        out[c] = trips[c].astype(float)
    out["speed_mps_max"] = trips["speed_mps_max"].astype(float)
    out["lane_changes_per_km"] = trips["event_lane_change_count"].astype(float) / trips["exposed_km"].astype(float)
    sd_vals = driver_sd.loc[trips["driver_id"].to_numpy()].to_numpy()
    for i, c in enumerate(SD_COLS):
        out[f"sd_{c}"] = sd_vals[:, i]
    return out[POOL].astype(float)


def reliability(trips: pd.DataFrame) -> dict:
    comps, labs = {}, {}
    for half, cond in (("odd", trips["trip_index"] % 2 == 1), ("even", trips["trip_index"] % 2 == 0)):
        t = build_driver_table(trips[cond])
        lab, comp = make_label(t[RATE_COLS])
        comps[half] = comp
        labs[half] = lab
    c = pd.DataFrame(comps)
    lab = pd.DataFrame(labs)
    rho = float(spearmanr(c["odd"], c["even"])[0])
    return {
        "split_half_label_agreement": float((lab["odd"] == lab["even"]).mean()),
        "chance_agreement": 0.5,
        "split_half_spearman": rho,
        "spearman_brown_full_reliability": 2 * rho / (1 + rho),
    }


def accuracy_by_distance() -> pd.DataFrame:
    p = pd.read_csv(OUT / "driver_risk_predictions.csv")
    median = p["composite_score"].median()
    p["distance_from_median"] = (p["composite_score"] - median).abs()
    p["quartile"] = pd.qcut(
        p["distance_from_median"], 4, labels=["Q1 closest to median", "Q2", "Q3", "Q4 furthest from median"]
    )
    pred = (p["logistic_regression__behaviour__prob_high"] >= 0.5).astype(int)
    truth = (p["risk_label"] == "high").astype(int)
    p["correct"] = (pred == truth).astype(int)
    out = p.groupby("quartile", observed=True).agg(
        drivers=("correct", "size"),
        accuracy=("correct", "mean"),
        max_distance_from_median=("distance_from_median", "max"),
    )
    return out.reset_index()


def make_pipe(est) -> Pipeline:
    return Pipeline(
        [
            ("impute", SimpleImputer(strategy="median")),
            ("scale", StandardScaler()),
            ("select", SelectKBest(score_func=f_classif)),
            ("model", est),
        ]
    )


def make_specs(mode: str, k_grid: list[int]) -> dict:
    k = {"select__k": k_grid}
    if mode == "driver":
        rf_est = RandomForestClassifier(n_estimators=200, random_state=SEED)
        rf_grid = {"model__max_depth": [3, 5, None], "model__min_samples_leaf": [1, 3, 5, 10]}
    else:
        rf_est = RandomForestClassifier(n_estimators=100, random_state=SEED)
        rf_grid = {"model__max_depth": [3, 6, None], "model__min_samples_leaf": [20, 50, 100]}
    return {
        "logistic_regression": (
            LogisticRegression(max_iter=5000, random_state=SEED),
            {"model__C": np.logspace(-3, 2, 6), "model__class_weight": [None, "balanced"], **k},
        ),
        "svm_rbf": (
            SVC(kernel="rbf", random_state=SEED),
            {"model__C": [0.1, 1.0, 10.0], "model__gamma": ["scale", 0.03, 0.3], **k},
        ),
        "random_forest": (
            rf_est,
            {**rf_grid, "model__max_features": ["sqrt", 0.5], **k},
        ),
    }


def score_of(model, X: pd.DataFrame) -> np.ndarray:
    if hasattr(model, "predict_proba"):
        return model.predict_proba(X)[:, 1]
    return 1.0 / (1.0 + np.exp(-model.decision_function(X)))


def unit_metrics(mode: str, s: np.ndarray, y_te: np.ndarray, ids_te) -> dict:
    if mode == "driver":
        unit_y, unit_s = y_te, s
    else:
        d = pd.DataFrame({"g": ids_te, "s": s, "y": y_te}).groupby("g").agg(s=("s", "mean"), y=("y", "first"))
        unit_y, unit_s = d["y"].to_numpy(), d["s"].to_numpy()
    pred = (unit_s >= 0.5).astype(int)
    return {
        "accuracy": accuracy_score(unit_y, pred),
        "balanced_accuracy": balanced_accuracy_score(unit_y, pred),
        "roc_auc": roc_auc_score(unit_y, unit_s) if len(np.unique(unit_y)) > 1 else np.nan,
    }


def evaluate(tag: str, mode: str, k_grid: list[int], data: dict) -> list[dict]:
    if mode == "driver":
        X, y = data["driver_X"], data["driver_y"]
        groups = None
        splits = list(RepeatedStratifiedKFold(n_splits=5, n_repeats=5, random_state=SEED).split(X, y))
    else:
        X, y, groups = data["trip_X"], data["trip_y"], data["groups"]
        splits = []
        for s in range(5):
            splits += list(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=s).split(X, y, groups))

    specs = make_specs(mode, k_grid)
    rows = []
    for fold_idx, (tr, te) in enumerate(splits):
        scores, info = {}, {}
        for name, (est, grid) in specs.items():
            if mode == "driver":
                inner, fit_kw = StratifiedKFold(n_splits=3, shuffle=True, random_state=SEED), {}
            else:
                inner = StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=SEED)
                fit_kw = {"groups": groups[tr]}
            gs = GridSearchCV(make_pipe(est), grid, cv=inner, scoring="accuracy", n_jobs=-1)
            gs.fit(X.iloc[tr], y[tr], **fit_kw)
            m = gs.best_estimator_
            scores[name] = score_of(m, X.iloc[te])
            mask = m.named_steps["select"].get_support()
            params = {k.replace("model__", ""): v for k, v in gs.best_params_.items() if k.startswith("model__")}
            info[name] = (
                int(gs.best_params_["select__k"]),
                ";".join(np.array(POOL)[mask]),
                json.dumps(params, default=str),
            )
        scores["ensemble"] = np.mean([scores[n] for n in specs], axis=0)
        ids_te = None if mode == "driver" else groups[te]
        for name, s in scores.items():
            k_sel, feats, params_json = info.get(name, (np.nan, "", "{}"))
            rows.append(
                {
                    "variant": tag,
                    "mode": mode,
                    "k_grid": str(k_grid),
                    "fold": fold_idx,
                    "model": name,
                    **unit_metrics(mode, s, y[te], ids_te),
                    "selected_k": k_sel,
                    "selected_features": feats,
                    "best_params": params_json,
                }
            )
        print(f"{tag}: fold {fold_idx + 1}/{len(splits)}", flush=True)
    return rows


def main() -> None:
    PUSH_OUT.mkdir(parents=True, exist_ok=True)
    trips = pd.read_parquet(TRIPS).reset_index(drop=True)

    assert set(POOL).isdisjoint(FORBIDDEN), set(POOL) & FORBIDDEN
    rel = reliability(trips)
    dist = accuracy_by_distance()
    (PUSH_OUT / "reliability.json").write_text(json.dumps(rel, indent=2))
    dist.to_csv(PUSH_OUT / "accuracy_by_distance.csv", index=False)
    print(json.dumps(rel, indent=2))
    print(dist.to_string(index=False))

    table = build_driver_table(trips)
    label, _ = make_label(table[RATE_COLS])
    driver_X = driver_frame(trips)
    driver_y = label.loc[driver_X.index].to_numpy()
    trip_X = trip_frame(trips)
    trip_y = label.loc[trips["driver_id"]].to_numpy()
    data = {
        "driver_X": driver_X,
        "driver_y": driver_y,
        "trip_X": trip_X,
        "trip_y": trip_y,
        "groups": trips["driver_id"].to_numpy(),
    }

    rows = []
    for tag, mode, k_grid in VARIANTS:
        rows += evaluate(tag, mode, k_grid, data)

    folds = pd.DataFrame(rows)
    folds.to_csv(PUSH_OUT / "push_fold_results.csv", index=False)
    metrics = (
        folds.groupby(["variant", "model"], sort=False)
        .agg(
            accuracy_mean=("accuracy", "mean"),
            accuracy_sd=("accuracy", "std"),
            balanced_accuracy_mean=("balanced_accuracy", "mean"),
            roc_auc_mean=("roc_auc", "mean"),
            roc_auc_sd=("roc_auc", "std"),
            n_folds=("accuracy", "size"),
        )
        .reset_index()
    )
    metrics.to_csv(PUSH_OUT / "push_metrics.csv", index=False)
    print(metrics.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
