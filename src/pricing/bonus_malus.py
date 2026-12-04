"""Risk-score-based bonus-malus premiums for the simulated driver population.

Inspired by the bonus-malus logic in "Near-miss telematics in motor insurance (2021)":
a driver's telematics risk score moves their premium up (malus) or down (bonus)
relative to a base premium. This is a simple, transparent formula for a research
simulation. It is not a replication of that paper's model, and it is not an
actuarial rate: there is no claims or loss data to calibrate against.

Formula
-------
s_i      = out-of-fold random forest probability that driver i is high risk
s_bar    = mean of s_i across the drivers
r_raw_i  = 1 + lam * (s_i - s_bar)               relativity before limits
r_cap_i  = clip(r_raw_i, r_min, r_max)           bonus/malus limits
r_i      = r_cap_i / mean(r_cap)                 rate-neutral rescaling
premium_i = P0 * r_i

Parameters
----------
P0     base annual premium for an average-risk driver (assumption)
lam    sensitivity: relativity change per unit of score above/below the average
r_min  largest bonus allowed (lower bound on relativity)
r_max  largest malus allowed (upper bound on relativity)

Rate neutrality: after rescaling, the average relativity is 1, so the average
premium equals P0. The scheme redistributes premium across drivers and does not
change the total.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

DEFAULT_INPUT = Path(
    "data/experiments/low_density_1run_full/risk_models/final_rf/driver_risk_classification.csv"
)
DEFAULT_OUTPUT = Path(
    "data/experiments/low_density_1run_full/risk_models/pricing/bonus_malus_premiums.csv"
)

BONUS_BELOW = 0.95  # final relativity below this is labelled a bonus
MALUS_ABOVE = 1.05  # final relativity above this is labelled a malus


def compute_premiums(
    scores: pd.Series,
    base_premium: float = 500.0,
    lam: float = 1.0,
    r_min: float = 0.80,
    r_max: float = 1.30,
) -> pd.DataFrame:
    """Return relativities and premiums for a series of risk scores in [0, 1]."""
    if not (0 < r_min <= 1 <= r_max):
        raise ValueError("Need 0 < r_min <= 1 <= r_max")
    if lam < 0:
        raise ValueError("lam must be non-negative")

    s = scores.astype(float)
    s_bar = s.mean()
    r_raw = 1.0 + lam * (s - s_bar)
    r_cap = r_raw.clip(lower=r_min, upper=r_max)
    r = r_cap / r_cap.mean()
    premium = base_premium * r

    band = pd.Series("standard", index=s.index)
    band[r < BONUS_BELOW] = "bonus"
    band[r > MALUS_ABOVE] = "malus"

    return pd.DataFrame(
        {
            "risk_score": s,
            "relativity_raw": r_raw,
            "relativity_capped": r_cap,
            "relativity": r,
            "premium": premium.round(2),
            "band": band,
        }
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--base-premium", type=float, default=500.0)
    parser.add_argument("--lam", type=float, default=1.0)
    parser.add_argument("--r-min", type=float, default=0.80)
    parser.add_argument("--r-max", type=float, default=1.30)
    args = parser.parse_args()

    drivers = pd.read_csv(args.input)
    result = compute_premiums(
        drivers["rf_prob_high_oof"],
        base_premium=args.base_premium,
        lam=args.lam,
        r_min=args.r_min,
        r_max=args.r_max,
    )
    out = pd.concat(
        [drivers[["driver_id", "composite_label"]], result], axis=1
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.output, index=False)

    print(f"Wrote {len(out)} premiums to {args.output}")
    print(f"Mean premium: {out['premium'].mean():.2f} (target {args.base_premium:.2f})")
    print(f"Premium range: {out['premium'].min():.2f} to {out['premium'].max():.2f}")
    print(out["band"].value_counts().to_string())


if __name__ == "__main__":
    main()
