"""Uncertainty and paired comparisons for the reference random forest (68.9% nested-CV accuracy).

Reads push/push_fold_results.csv (driver-level, k tuned in {8, 10, 13, 17}, 25 outer folds).
Writes:
    push/paired_comparisons.csv    reference model minus each other model, fold by fold
    push/reference_uncertainty.json  fold mean and SD, sampling interval, and the cell-rank check

The fold SD describes how much accuracy varies between test sets. It is not the uncertainty of the
mean. The sampling interval treats the 300 drivers as independent draws (Wilson score interval).

The paired t-tests treat the 25 folds as independent. They are not: each driver appears in every
repeat, so the p-values are optimistic. Read them as a rough guide only.

Run from the project root:
    .venv/bin/python src/risk_models/compare_reference.py
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
from driver_risk_models import OUT  # noqa: E402

REFERENCE = "random_forest"
VARIANT = "driver_kgrid"
OTHERS = ["logistic_regression", "svm_rbf", "ensemble"]
N_DRIVERS = 300


def wilson_interval(p: float, n: int, z: float = 1.96) -> tuple[float, float]:
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return centre - half, centre + half


def main() -> None:
    push = OUT / "push"
    folds = pd.read_csv(push / "push_fold_results.csv")
    metrics = pd.read_csv(push / "push_metrics.csv")

    acc = folds[folds.variant == VARIANT].pivot(index="fold", columns="model", values="accuracy")
    rows = []
    for other in OTHERS:
        diff = acc[REFERENCE] - acc[other]
        _, p = stats.ttest_rel(acc[REFERENCE], acc[other])
        rows.append(
            {
                "comparison": f"{REFERENCE} minus {other}",
                "mean_difference_points": round(100 * diff.mean(), 2),
                "sd_of_difference_points": round(100 * diff.std(), 2),
                "folds_reference_higher": int((diff > 1e-12).sum()),
                "folds_tied": int((diff.abs() <= 1e-12).sum()),
                "folds_reference_lower": int((diff < -1e-12).sum()),
                "folds": int(len(diff)),
                "paired_t_p_optimistic": round(float(p), 3),
            }
        )
    pd.DataFrame(rows).to_csv(push / "paired_comparisons.csv", index=False)

    ref_mean = float(acc[REFERENCE].mean())
    lo, hi = wilson_interval(ref_mean, N_DRIVERS)
    cell_means = metrics.set_index(["variant", "model"])["accuracy_mean"]
    best_cell = cell_means.idxmax()
    uncertainty = {
        "reference": f"{VARIANT} / {REFERENCE}",
        "fold_mean_accuracy": round(ref_mean, 4),
        "fold_sd_points": round(100 * float(acc[REFERENCE].std()), 2),
        "sampling_se_points": round(100 * math.sqrt(ref_mean * (1 - ref_mean) / N_DRIVERS), 2),
        "sampling_95_interval_wilson": [round(lo, 4), round(hi, 4)],
        "highest_mean_of_16_cells": list(best_cell),
        "reference_is_highest": bool(best_cell == (VARIANT, REFERENCE)),
        "note": "Sampling interval treats the 300 drivers as independent. It does not cover the choice among 16 cells.",
    }
    (push / "reference_uncertainty.json").write_text(json.dumps(uncertainty, indent=2))

    print(pd.DataFrame(rows).to_string(index=False))
    print(json.dumps(uncertainty, indent=2))


if __name__ == "__main__":
    main()
