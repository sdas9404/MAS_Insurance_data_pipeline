"""Bonus-malus class ladder priced from random forest out-of-fold risk scores.

Each driver is placed on a 5-step bonus-malus ladder using the quintile of their
out-of-fold random forest probability of being high risk. Premium = base premium
x the ladder coefficient for that class.

Assumptions (research simulation, no claims data):
- The ladder is built from the RF score alone; there is no claims history, so
  classes do not move over time (no bonus/malus transitions are applied).
- Ladder coefficients are set so that equal-sized classes average to 1.00, so the
  book's average premium equals the base premium.
- Base premium and ladder values are assumptions, not estimates from losses.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

DEFAULT_INPUT = Path(
    "data/experiments/low_density_1run_full/risk_models/final_rf/driver_risk_classification.csv"
)
DEFAULT_OUTPUT = Path(
    "data/experiments/low_density_1run_full/risk_models/pricing/bonus_malus_ladder_premiums.csv"
)

# Class 1 = lowest risk (largest bonus), class 5 = highest risk (largest malus).
LADDER = {1: 0.80, 2: 0.90, 3: 1.00, 4: 1.10, 5: 1.20}
LADDER_NAMES = {1: "bonus-2", 2: "bonus-1", 3: "standard", 4: "malus-1", 5: "malus-2"}


def assign_classes(scores: pd.Series, n_classes: int = 5) -> pd.Series:
    """Quantile-based classes: 1 = lowest scores, n_classes = highest scores."""
    labels = list(range(1, n_classes + 1))
    return pd.qcut(scores.rank(method="first"), q=n_classes, labels=labels).astype(int)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--base-premium", type=float, default=500.0)
    args = parser.parse_args()

    drivers = pd.read_csv(args.input)
    cls = assign_classes(drivers["rf_prob_high_oof"])
    coef = cls.map(LADDER)

    out = pd.DataFrame(
        {
            "driver_id": drivers["driver_id"],
            "composite_label": drivers["composite_label"],
            "rf_prob_high_oof": drivers["rf_prob_high_oof"].round(4),
            "bm_class": cls,
            "bm_class_name": cls.map(LADDER_NAMES),
            "bm_coefficient": coef,
            "premium": (args.base_premium * coef).round(2),
        }
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.output, index=False)

    print(f"Wrote {len(out)} premiums to {args.output}")
    print(f"Mean premium: {out['premium'].mean():.2f} (base {args.base_premium:.2f})")
    summary = (
        out.groupby(["bm_class", "bm_class_name"])
        .agg(
            drivers=("driver_id", "size"),
            rf_prob_min=("rf_prob_high_oof", "min"),
            rf_prob_max=("rf_prob_high_oof", "max"),
            premium=("premium", "first"),
            share_high_label=("composite_label", lambda s: (s == "high").mean()),
        )
        .round(3)
    )
    print(summary.to_string())


if __name__ == "__main__":
    main()
