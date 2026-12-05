"""Load the one simulated run: trips, the existing composite label, behaviour features, label ingredients."""
from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from . import config as C

sys.path.insert(0, str(C.ROOT / "src/risk_models"))
from driver_risk_models import TRIPS, build_driver_table, make_label  # noqa: E402
from push_accuracy_models import FORBIDDEN, RATE_COLS, WEIGHT_FOR  # noqa: E402

FEATURES = list(WEIGHT_FOR) + ["speed_mps_max", "lane_changes_per_km"]
INGREDIENTS = ["ttc", "headway", "harsh", "speeding"]
_SUMS = ["low_ttc_true_samples", "low_ttc_sample_count", "short_headway_true_samples", "short_headway_sample_count",
         "above_lane_limit_true_samples", "above_lane_limit_sample_count", "event_harsh_acceleration_count",
         "event_hard_braking_count", "exposed_km"]


def load():
    """Return a dict with trips sorted by (driver, trip_index); every driver has exactly 10 trips."""
    t = pd.read_parquet(TRIPS).sort_values(["driver_id", "trip_index"]).reset_index(drop=True)
    assert (t.groupby("driver_id").size() == C.N_TRIPS).all()
    drivers = t.driver_id.to_numpy()[:: C.N_TRIPS]
    label, composite = make_label(build_driver_table(t)[RATE_COLS])
    saved = pd.read_csv(C.RF_MAIN).set_index("driver_id").loc[drivers]
    assert ((saved.composite_label == "high").astype(int).to_numpy() == label.loc[drivers].to_numpy()).all(), \
        "rebuilt label differs from the saved composite_label"
    pop = pd.read_csv(C.DRIVERS).set_index("driver_id").loc[drivers]

    X = t[list(WEIGHT_FOR) + ["speed_mps_max"]].astype(float).copy()
    X["lane_changes_per_km"] = t.event_lane_change_count / t.exposed_km
    X = X[FEATURES]
    banned = FORBIDDEN | {"risk_nature", "age_group", "gender", "experience", "driver_id", "trip_index"}
    assert not (set(FEATURES) & banned) and not any(f.startswith("sd_") for f in FEATURES)

    return {
        "trips": t, "drivers": drivers, "X": X,
        "y": label.loc[drivers].to_numpy(), "composite": composite.loc[drivers].to_numpy(),
        "natures": pop.risk_nature.to_numpy(), "rf_main": saved.rf_prob_high_oof.to_numpy(),
        "sums": t[_SUMS].to_numpy(float).reshape(len(drivers), C.N_TRIPS, len(_SUMS)),
    }


def ingredient_rates(sums, idx):
    """Label ingredients pooled over the trip positions idx, one row per driver."""
    s = sums[:, idx, :].sum(1)
    c = {k: s[:, j] for j, k in enumerate(_SUMS)}

    def f(n, d):
        return n / np.where(d > 0, d, np.nan)

    return pd.DataFrame({
        "ttc": f(c["low_ttc_true_samples"], c["low_ttc_sample_count"]),
        "headway": f(c["short_headway_true_samples"], c["short_headway_sample_count"]),
        "harsh": f(c["event_harsh_acceleration_count"] + c["event_hard_braking_count"], c["exposed_km"]),
        "speeding": f(c["above_lane_limit_true_samples"], c["above_lane_limit_sample_count"]),
    })


def trip_scores(scorer):
    """Out-of-fold trip scores as a drivers x 10 matrix (built by shared.scorer)."""
    s = pd.read_csv(C.SCORER_DIR / "trip_scores.csv").sort_values(["driver_id", "trip_index"])
    return s[f"score_{scorer}"].to_numpy().reshape(-1, C.N_TRIPS)


def v_values(P):
    q = np.percentile(P, [70, 80, 90, 95, 100])
    return dict(zip(C.V_LABELS, [*q.tolist(), 1.0]))
