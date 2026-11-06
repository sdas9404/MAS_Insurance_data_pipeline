"""Log-link premium GLM adapted from Guillen, Nielsen & Pérez-Marín (2021).

Literature equation (Guillen et al. 2021, Section 3, Model 3 and Section 3.2):
    E[Y_i | x_i, E_i] = T_i * exp(x_i' beta) * exp(E_i' alpha)
    pure premium_i     = C_bar * exp(x_i' beta) * exp(E_i' alpha)
where x_i are rating factors, E_i are telematics event counts, C_bar the average claim cost.

Adaptation to this simulation (no claims data, so the coefficients are fitted to the
bonus-malus ladder premium rather than to losses):
    premium_i = exp(beta_0 + beta_r * s_i + alpha' z_i)
- s_i: out-of-fold RF probability of high risk (the rating factor x_i).
- z_i: standardised driving features (the telematics term E_i).
- exp(beta_0): baseline premium at s = 0 and average telematics.

Fitting: a Gamma GLM with log link (sklearn GammaRegressor), which is the standard
positive-response analogue of the paper's log-link model.

Target: the bonus-malus ladder premium. The ladder is itself a function of the RF
score, so the fit measures how well the exponential form reproduces it, not loss
prediction.

Run from the project root:
    .venv/bin/python -m src.pricing.literature_glm_price
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import GammaRegressor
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
    "data/experiments/low_density_1run_full/risk_models/pricing/literature_glm_premiums.csv"
)


def make_glm() -> GammaRegressor:
    # GammaRegressor always uses the log link.
    return GammaRegressor(alpha=1e-6, max_iter=10000)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--features", type=Path, default=DEFAULT_FEATURES)
    parser.add_argument("--scores", type=Path, default=DEFAULT_SCORES)
    parser.add_argument("--premiums", type=Path, default=DEFAULT_PREMIUMS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    df = build_dataset(args.features, args.scores, args.premiums)
    s = df["rf_prob_high_oof"].to_numpy().reshape(-1, 1)
    z = StandardScaler().fit_transform(df[BEHAVIOUR_FEATURES])
    X = np.hstack([s, z])
    cols = ["rf_risk_score"] + BEHAVIOUR_FEATURES
    y = df["y_premium"].to_numpy()

    cv = KFold(n_splits=5, shuffle=True, random_state=42)
    cv_pred = cross_val_predict(make_glm(), X, y, cv=cv)
    cv_r2 = r2_score(y, cv_pred)
    cv_mae = mean_absolute_error(y, cv_pred)

    model = make_glm().fit(X, y)
    fitted = model.predict(X)
    b0 = float(model.intercept_)
    print("Model: premium = exp(beta_0 + beta_r * s + alpha' z)   [Gamma GLM, log link]")
    print(f"exp(beta_0) baseline at s = 0, average telematics: {np.exp(b0):.2f}")
    print(f"In-sample R2 = {r2_score(y, fitted):.3f}, MAE = {mean_absolute_error(y, fitted):.2f}")
    print(f"5-fold CV R2 = {cv_r2:.3f}, MAE = {cv_mae:.2f}")
    print("\nCoefficients (multiplier = exp(coef)):")
    coef_table = pd.DataFrame(
        {"coef": model.coef_, "multiplier": np.exp(model.coef_)}, index=cols
    ).round(4)
    print(coef_table.to_string())
    print(
        "\nrf_risk_score multiplier is per 1.0 of probability; "
        "telematics multipliers are per 1 SD."
    )

    out = df[["driver_id", "rf_prob_high_oof", "y_premium"]].copy()
    out["premium_glm_fitted"] = fitted.round(2)
    out["premium_glm_cv"] = cv_pred.round(2)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.output, index=False)
    print(f"\nWrote {len(out)} premiums to {args.output}")
    print(f"Premium range (fitted): {fitted.min():.2f} to {fitted.max():.2f}")


if __name__ == "__main__":
    main()
