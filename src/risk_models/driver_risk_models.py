"""Driver behaviour risk models for data/experiments/low_density_1run_full.

Label (behaviour-based, not a crash or claims outcome)
    Four exposure rates, one per literature family in docs/risk_model_literature.docx:
      1. low-TTC fraction            (low_ttc_true_samples / low_ttc_sample_count)
      2. short-headway fraction      (short_headway_true_samples / short_headway_sample_count)
      3. harsh kinematics per km     ((harsh acceleration + hard braking events) / exposed_km)
      4. above-lane-limit fraction   (above_lane_limit_true_samples / above_lane_limit_sample_count)
    Rates are pooled across each driver's trips (sum numerators / sum denominators).
    Each rate is converted to a percentile rank, the four ranks are averaged into a composite,
    and drivers above the median composite are labelled high risk (1), the rest low risk (0).

Features (driver behaviour only)
    Speed choice, acceleration and braking control, following distance and lane changes,
    averaged or pooled per driver across that driver's trips. See BEHAVIOUR_FEATURES.
    Excluded: label ingredients (counts, fractions, per-km rates, sample counts, TTC and
    headway minima), traffic and route context (leader speed, leader presence, lane position,
    time loss, waiting), demographics (age, gender, licence stage), configured simulator
    parameters, identifiers, route and timing columns, and risk_nature.

Models
    Algorithms: logistic regression, random forest, gradient boosting, all on the behaviour
    features. Plus a majority-class baseline.

Evaluation
    Stratified repeated 5-fold CV (10 repeats, fixed seed). Scalers and imputers are fitted
    inside each fold via Pipeline. Reported: accuracy, balanced accuracy and ROC-AUC (mean and sd
    across the 50 folds), and a confusion matrix from per-driver out-of-fold probabilities averaged
    over the 10 repeats. A driver is predicted high risk when that probability is at least 0.5.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    confusion_matrix,
    roc_auc_score,
)
from sklearn.model_selection import RepeatedStratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
EXP = ROOT / "data/experiments/low_density_1run_full"
TRIPS = EXP / "engineered/trip_features_engineered_run_0001.parquet"
OUT = EXP / "risk_models"

SEED = 42
N_SPLITS = 5
N_REPEATS = 10

# Trip-level behaviour columns averaged across each driver's trips (pandas mean skips NaN).
BEHAVIOUR_MEAN_COLS = [
    "speed_mps_mean",          # speed choice
    "median_speed_mps",
    "p95_speed_mps",
    "speed_mps_max",
    "accel_mps2_mean",         # acceleration and braking control
    "accel_mps2_max",
    "positive_accel_mps2_mean",
    "braking_mps2_mean",
    "jerk_mps3_mean",
    "abs_jerk_mps3_mean",
    "time_headway_s_mean",     # following distance and approach
    "relative_speed_mps_mean",
]

# Behaviour features used by the models: the means above plus lane changes per km.
BEHAVIOUR_FEATURES = BEHAVIOUR_MEAN_COLS + ["lane_changes_per_km"]

# Columns summed across trips, used for pooled label rates and lane-change exposure.
SUM_COLS = [
    "exposed_km",
    "low_ttc_true_samples",
    "low_ttc_sample_count",
    "short_headway_true_samples",
    "short_headway_sample_count",
    "above_lane_limit_true_samples",
    "above_lane_limit_sample_count",
    "event_harsh_acceleration_count",
    "event_hard_braking_count",
    "event_lane_change_count",
]


def build_driver_table(trips: pd.DataFrame) -> pd.DataFrame:
    g = trips.groupby("driver_id")
    sums = g[SUM_COLS].sum()
    means = g[BEHAVIOUR_MEAN_COLS].mean()

    for col in ["low_ttc_sample_count", "short_headway_sample_count", "above_lane_limit_sample_count", "exposed_km"]:
        if (sums[col] <= 0).any():
            raise ValueError(f"Zero denominator in {col} for some driver")

    rates = pd.DataFrame(index=sums.index)
    rates["ttc_low_fraction"] = sums["low_ttc_true_samples"] / sums["low_ttc_sample_count"]
    rates["short_headway_fraction"] = sums["short_headway_true_samples"] / sums["short_headway_sample_count"]
    rates["harsh_kinematic_per_km"] = (
        sums["event_harsh_acceleration_count"] + sums["event_hard_braking_count"]
    ) / sums["exposed_km"]
    rates["above_limit_fraction"] = sums["above_lane_limit_true_samples"] / sums["above_lane_limit_sample_count"]

    behaviour = means.copy()
    behaviour["lane_changes_per_km"] = sums["event_lane_change_count"] / sums["exposed_km"]

    table = pd.concat([rates, behaviour], axis=1)
    table["exposed_km_total"] = sums["exposed_km"]
    table["trips"] = g.size()
    return table


def make_label(rates: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    ranks = rates.rank(pct=True)
    composite = ranks.mean(axis=1)
    median = composite.median()
    label = (composite > median).astype(int)
    return label, composite


MODELS = {
    "logistic_regression": lambda: make_pipeline(
        SimpleImputer(strategy="median"),
        StandardScaler(),
        LogisticRegression(max_iter=5000, C=1.0),
    ),
    "random_forest": lambda: make_pipeline(
        SimpleImputer(strategy="median"),
        RandomForestClassifier(n_estimators=300, min_samples_leaf=3, random_state=SEED, n_jobs=-1),
    ),
    "gradient_boosting": lambda: make_pipeline(
        SimpleImputer(strategy="median"),
        GradientBoostingClassifier(
            n_estimators=150, max_depth=2, learning_rate=0.05, subsample=0.8, random_state=SEED
        ),
    ),
}


def cross_validate(make_model, X: pd.DataFrame, y: np.ndarray) -> dict:
    cv = RepeatedStratifiedKFold(n_splits=N_SPLITS, n_repeats=N_REPEATS, random_state=SEED)
    rep_prob = np.zeros((N_REPEATS, len(y)))
    accs, bals, aucs = [], [], []
    for i, (tr, te) in enumerate(cv.split(X, y)):
        r = i // N_SPLITS
        model = make_model()
        model.fit(X.iloc[tr], y[tr])
        p = model.predict_proba(X.iloc[te])[:, 1]
        rep_prob[r, te] = p
        pred = (p >= 0.5).astype(int)
        accs.append(accuracy_score(y[te], pred))
        bals.append(balanced_accuracy_score(y[te], pred))
        aucs.append(roc_auc_score(y[te], p) if len(np.unique(y[te])) > 1 else np.nan)

    oof_prob = rep_prob.mean(axis=0)
    oof_pred = (oof_prob >= 0.5).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, oof_pred, labels=[0, 1]).ravel()
    return {
        "accuracy_mean": float(np.mean(accs)),
        "accuracy_sd": float(np.std(accs, ddof=1)),
        "balanced_accuracy_mean": float(np.mean(bals)),
        "balanced_accuracy_sd": float(np.std(bals, ddof=1)),
        "roc_auc_mean": float(np.nanmean(aucs)),
        "roc_auc_sd": float(np.nanstd(aucs, ddof=1)),
        "oof_accuracy": float(accuracy_score(y, oof_pred)),
        "oof_tn": int(tn),
        "oof_fp": int(fp),
        "oof_fn": int(fn),
        "oof_tp": int(tp),
        "oof_prob": oof_prob,
    }


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    trips = pd.read_parquet(TRIPS)
    table = build_driver_table(trips)

    rates = table[
        ["ttc_low_fraction", "short_headway_fraction", "harsh_kinematic_per_km", "above_limit_fraction"]
    ]
    label, composite = make_label(rates)
    table["composite_score"] = composite
    table["risk_label"] = label
    median = composite.median()

    X = table[BEHAVIOUR_FEATURES].astype(float)
    y = label.to_numpy()

    # Baseline: majority class (ties resolve to class 1, accuracy about 0.5).
    results = []
    baseline = cross_validate(lambda: DummyClassifier(strategy="most_frequent"), X, y)
    baseline_row = {"model": "majority_class_baseline", "feature_view": "none", "n_features": 0}
    baseline_row.update({k: v for k, v in baseline.items() if k != "oof_prob"})
    results.append(baseline_row)

    oof_probs = {}
    for algo_name, make_model in MODELS.items():
        name = f"{algo_name}__behaviour"
        out = cross_validate(make_model, X, y)
        oof_probs[name] = out.pop("oof_prob")
        row = {"model": name, "feature_view": "behaviour", "n_features": X.shape[1]}
        row.update(out)
        results.append(row)
        print(f"{name:35s} acc={row['accuracy_mean']:.3f}±{row['accuracy_sd']:.3f} "
              f"bal={row['balanced_accuracy_mean']:.3f} auc={row['roc_auc_mean']:.3f}")

    metrics = pd.DataFrame(results)
    metrics.to_csv(OUT / "model_metrics.csv", index=False)

    preds = pd.DataFrame(
        {
            "driver_id": table.index,
            "composite_score": composite.values,
            "risk_label": np.where(y == 1, "high", "low"),
        }
    )
    for name, prob in oof_probs.items():
        preds[f"{name}__prob_high"] = prob
        preds[f"{name}__pred"] = np.where(prob >= 0.5, "high", "low")
    preds.to_csv(OUT / "driver_risk_predictions.csv", index=False)

    table.reset_index().to_csv(OUT / "driver_features_and_label.csv", index=False)

    summary = {
        "n_drivers": int(len(table)),
        "n_high": int(y.sum()),
        "n_low": int(len(y) - y.sum()),
        "label_median_composite": float(median),
        "features": BEHAVIOUR_FEATURES,
        "cv": {"n_splits": N_SPLITS, "n_repeats": N_REPEATS, "seed": SEED},
    }
    (OUT / "run_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
