"""Price model: predict the bonus-malus premium from driving features and the RF risk score.

Target y: the bonus-malus ladder premium (bonus_malus_ladder_premiums.csv).
Inputs:
  - Behaviour features from the simulation (label ingredients are excluded).
  - Model A: behaviour features only.
  - Model B: behaviour features + the RF out-of-fold risk probability and the RF
    binary high/low prediction.

Caveat: y is itself a function of the RF score (the ladder is built from it), so
Model B can only reproduce the ladder. Its fit shows how well the features and
score reconstruct the price rule, not how well they predict real losses.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import KFold, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

RISK_DIR = Path("data/experiments/low_density_1run_full/risk_models")
DEFAULT_FEATURES = RISK_DIR / "driver_features_and_label.csv"
DEFAULT_SCORES = RISK_DIR / "final_rf" / "driver_risk_classification.csv"
DEFAULT_PREMIUMS = RISK_DIR / "pricing" / "bonus_malus_ladder_premiums.csv"
DEFAULT_OUTPUT = RISK_DIR / "pricing" / "price_model_predictions.csv"

# Behaviour features, excluding the label's own ingredients (rates, counts, TTC and headway fractions).
BEHAVIOUR_FEATURES = [
    "speed_mps_mean",
    "speed_mps_max",
    "braking_mps2_mean",
    "positive_accel_mps2_mean",
    "abs_jerk_mps3_mean",
    "time_headway_s_mean",
    "lane_changes_per_km",
]
RISK_FEATURES = ["rf_prob_high_oof", "rf_predicted_high"]


def build_dataset(features_path: Path, scores_path: Path, premiums_path: Path) -> pd.DataFrame:
    feats = pd.read_csv(features_path)[["driver_id"] + BEHAVIOUR_FEATURES]
    scores = pd.read_csv(scores_path)[["driver_id", "rf_prob_high_oof", "rf_predicted"]]
    scores["rf_predicted_high"] = (scores["rf_predicted"] == "high").astype(int)
    prem = pd.read_csv(premiums_path)[["driver_id", "premium"]].rename(columns={"premium": "y_premium"})
    df = feats.merge(scores.drop(columns="rf_predicted"), on="driver_id").merge(prem, on="driver_id")
    if len(df) != 300:
        raise ValueError(f"Expected 300 drivers after joining, got {len(df)}")
    return df


def make_model(alpha: float) -> object:
    return make_pipeline(StandardScaler(), Ridge(alpha=alpha))


def evaluate(df: pd.DataFrame, cols: list[str], alpha: float, folds: int = 5) -> dict:
    X = df[cols].to_numpy()
    y = df["y_premium"].to_numpy()
    cv = KFold(n_splits=folds, shuffle=True, random_state=42)
    pred = cross_val_predict(make_model(alpha), X, y, cv=cv)
    return {
        "cv_r2": r2_score(y, pred),
        "cv_mae": mean_absolute_error(y, pred),
        "cv_pred": pred,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--features", type=Path, default=DEFAULT_FEATURES)
    parser.add_argument("--scores", type=Path, default=DEFAULT_SCORES)
    parser.add_argument("--premiums", type=Path, default=DEFAULT_PREMIUMS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--alpha", type=float, default=1.0, help="Ridge penalty")
    args = parser.parse_args()

    df = build_dataset(args.features, args.scores, args.premiums)
    a = evaluate(df, BEHAVIOUR_FEATURES, args.alpha)
    b = evaluate(df, BEHAVIOUR_FEATURES + RISK_FEATURES, args.alpha)

    print("Model A: behaviour features only")
    print(f"  5-fold CV R2 = {a['cv_r2']:.3f}, MAE = {a['cv_mae']:.2f}")
    print("Model B: behaviour features + RF score (requested model)")
    print(f"  5-fold CV R2 = {b['cv_r2']:.3f}, MAE = {b['cv_mae']:.2f}")

    final_cols = BEHAVIOUR_FEATURES + RISK_FEATURES
    model = make_model(args.alpha).fit(df[final_cols].to_numpy(), df["y_premium"].to_numpy())
    coefs = pd.Series(model[-1].coef_ / model[0].scale_, index=final_cols)
    print("\nModel B coefficients (per raw unit of each feature):")
    print(coefs.round(3).to_string())
    print(f"Intercept: {model[-1].intercept_ - np.sum(model[-1].coef_ * model[0].mean_ / model[0].scale_):.3f}")

    out = df[["driver_id", "y_premium"]].copy()
    out["pred_model_A"] = a["cv_pred"].round(2)
    out["pred_model_B"] = b["cv_pred"].round(2)
    out["pred_model_B_in_sample"] = model.predict(df[final_cols].to_numpy()).round(2)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.output, index=False)
    print(f"\nWrote {len(out)} predictions to {args.output}")


if __name__ == "__main__":
    main()
