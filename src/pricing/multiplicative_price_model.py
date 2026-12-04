"""Multiplicative premium model: P = P_base * exp(telematics) * p_risk.

    premium_i = P_base * exp(theta' z_i) * p_i

- P_base: baseline premium at average telematics behaviour (fitted).
- z_i: standardised telematics features (behaviour features, no label ingredients).
- exp(theta' z_i): telematics multiplier. exp(theta_j) is the multiplier for a
  one-standard-deviation increase in feature j.
- p_i: out-of-fold RF probability of high risk, entering with elasticity 1.

Fitting: taking logs gives log(premium_i) - log(p_i) = log(P_base) + theta' z_i,
an ordinary linear regression with the log of the RF probability as an offset.

Target: the bonus-malus ladder premium. That premium is itself a function of the
RF score, so the fit measures how well a multiplicative telematics term can
reproduce it. It is not evidence about real losses.

Run from the project root:
    .venv/bin/python -m src.pricing.multiplicative_price_model
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.model_selection import KFold, cross_val_predict
from sklearn.preprocessing import StandardScaler

from src.pricing.price_model import (
    BEHAVIOUR_FEATURES,
    DEFAULT_FEATURES,
    DEFAULT_PREMIUMS,
    DEFAULT_SCORES,
    build_dataset,
)

DEFAULT_OUTPUT = Path(
    "data/experiments/low_density_1run_full/risk_models/pricing/multiplicative_price_predictions.csv"
)


def fit_multiplicative(z: np.ndarray, p: np.ndarray, y: np.ndarray) -> LinearRegression:
    """Fit log(y) - log(p) = log(P_base) + theta' z by least squares."""
    target = np.log(y) - np.log(p)
    return LinearRegression().fit(z, target)


def predict_multiplicative(model: LinearRegression, z: np.ndarray, p: np.ndarray) -> np.ndarray:
    return np.exp(model.intercept_ + z @ model.coef_) * p


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--features", type=Path, default=DEFAULT_FEATURES)
    parser.add_argument("--scores", type=Path, default=DEFAULT_SCORES)
    parser.add_argument("--premiums", type=Path, default=DEFAULT_PREMIUMS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    df = build_dataset(args.features, args.scores, args.premiums)
    p = df["rf_prob_high_oof"].to_numpy()
    y = df["y_premium"].to_numpy()
    if (p <= 0).any():
        raise ValueError("RF probabilities must be positive for the log offset")

    scaler = StandardScaler().fit(df[BEHAVIOUR_FEATURES])
    z = scaler.transform(df[BEHAVIOUR_FEATURES])

    # Cross-validated predictions on the premium scale.
    cv = KFold(n_splits=5, shuffle=True, random_state=42)
    target = np.log(y) - np.log(p)
    log_pred = cross_val_predict(LinearRegression(), z, target, cv=cv)
    cv_pred = np.exp(log_pred) * p
    cv_r2 = r2_score(y, cv_pred)
    cv_mae = mean_absolute_error(y, cv_pred)

    model = fit_multiplicative(z, p, y)
    in_sample = predict_multiplicative(model, z, p)

    p_base = float(np.exp(model.intercept_))
    print("Model: premium = P_base * exp(theta' z) * p_risk")
    print(f"P_base (baseline premium at average telematics): {p_base:.2f}")
    print(f"5-fold CV R2 = {cv_r2:.3f}, MAE = {cv_mae:.2f}")
    print(f"In-sample R2 = {r2_score(y, in_sample):.3f}, MAE = {mean_absolute_error(y, in_sample):.2f}")
    print("\nTelematics terms (per 1 SD increase in each feature):")
    coef_table = pd.DataFrame(
        {"theta": model.coef_, "multiplier_per_1SD": np.exp(model.coef_)},
        index=BEHAVIOUR_FEATURES,
    ).round(4)
    print(coef_table.to_string())

    out = df[["driver_id", "rf_prob_high_oof", "y_premium"]].copy()
    out["premium_multiplicative_cv"] = cv_pred.round(2)
    out["premium_multiplicative_fit"] = in_sample.round(2)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.output, index=False)
    print(f"\nWrote {len(out)} predictions to {args.output}")


if __name__ == "__main__":
    main()
