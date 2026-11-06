"""Selected model: random forest, driver level, k tuned in {8, 10, 13, 17} (68.9% nested-CV accuracy).

1. Reproduce the nested-CV out-of-fold predictions for this model. Each driver's score is the average
   of its out-of-fold probabilities over the 5 repeats. The fold-mean accuracy should match 68.9%.
2. Fit the final forest on all 300 drivers, with hyperparameters tuned by an inner 3-fold CV.
3. Count high and low risk drivers, overall and by assigned demographics (age group, gender,
   licence stage). Demographics are used only to describe the results. They are not model inputs.
   risk_nature is not used.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency
from sklearn.metrics import accuracy_score
from sklearn.model_selection import GridSearchCV, RepeatedStratifiedKFold, StratifiedKFold

sys.path.insert(0, str(Path(__file__).resolve().parent))
from driver_risk_models import OUT, TRIPS, build_driver_table, make_label  # noqa: E402
from push_accuracy_models import RATE_COLS, SEED, driver_frame, make_pipe, make_specs  # noqa: E402

FINAL_OUT = OUT / "final_rf"
DEMO = ["age_group", "gender", "experience"]
K_GRID = [8, 10, 13, 17]


def breakdown(df: pd.DataFrame, by: str) -> pd.DataFrame:
    d = df.assign(
        high_pred=(df["rf_predicted"] == "high").astype(int),
        high_comp=(df["composite_label"] == "high").astype(int),
        agree=df["agree_with_composite"].astype(int),
    )
    g = d.groupby(by)
    out = pd.DataFrame(
        {
            "drivers": g.size(),
            "rf_high": g["high_pred"].sum(),
            "rf_low": g.size() - g["high_pred"].sum(),
            "rf_high_share": g["high_pred"].mean(),
            "composite_high": g["high_comp"].sum(),
            "agree_with_composite": g["agree"].mean(),
        }
    )
    out.index.name = "group"
    return out.reset_index().assign(dimension=by)[
        ["dimension", "group", "drivers", "rf_high", "rf_low", "rf_high_share", "composite_high", "agree_with_composite"]
    ]


def chi_square(df: pd.DataFrame, by: str) -> dict:
    table = pd.crosstab(df[by], df["rf_predicted"])
    chi2, p, dof, expected = chi2_contingency(table)
    return {
        "dimension": by,
        "chi2": float(chi2),
        "dof": int(dof),
        "p_value": float(p),
        "min_expected_count": float(expected.min()),
    }


def main() -> None:
    FINAL_OUT.mkdir(parents=True, exist_ok=True)
    trips = pd.read_parquet(TRIPS).reset_index(drop=True)
    assert (trips.groupby("driver_id")[DEMO].nunique() <= 1).all().all()

    table = build_driver_table(trips)
    label, composite = make_label(table[RATE_COLS])
    X = driver_frame(trips)
    y = label.loc[X.index].to_numpy()
    ids = X.index.to_numpy()

    est, grid = make_specs("driver", K_GRID)["random_forest"]

    # 1. Out-of-fold predictions from the same nested CV that produced 68.9%.
    outer = RepeatedStratifiedKFold(n_splits=5, n_repeats=5, random_state=SEED)
    rep = np.zeros((5, len(y)))
    fold_acc = []
    for i, (tr, te) in enumerate(outer.split(X, y)):
        r = i // 5
        gs = GridSearchCV(
            make_pipe(est),
            grid,
            cv=StratifiedKFold(n_splits=3, shuffle=True, random_state=SEED),
            scoring="accuracy",
            n_jobs=-1,
        )
        gs.fit(X.iloc[tr], y[tr])
        p = gs.best_estimator_.predict_proba(X.iloc[te])[:, 1]
        rep[r, te] = p
        fold_acc.append(accuracy_score(y[te], (p >= 0.5).astype(int)))
    oof = rep.mean(axis=0)
    reproduced = float(np.mean(fold_acc))
    print(f"nested-CV fold-mean accuracy (reproduction): {reproduced:.4f}", flush=True)

    # 2. Final forest on all 300 drivers.
    gs_final = GridSearchCV(
        make_pipe(est),
        grid,
        cv=StratifiedKFold(n_splits=3, shuffle=True, random_state=SEED),
        scoring="accuracy",
        n_jobs=-1,
    )
    gs_final.fit(X, y)
    final = gs_final.best_estimator_
    mask = final.named_steps["select"].get_support()
    final_info = {
        "selected_k": int(gs_final.best_params_["select__k"]),
        "selected_features": list(X.columns[mask]),
        "hyperparameters": {k.replace("model__", ""): v for k, v in gs_final.best_params_.items() if k.startswith("model__")},
        "inner_cv_accuracy": float(gs_final.best_score_),
        "in_sample_agreement_with_composite": float(accuracy_score(y, final.predict(X))),
    }

    # 3. Per-driver table with demographics attached (for description only).
    demo = trips.groupby("driver_id")[DEMO].first().loc[ids]
    pred = pd.DataFrame(
        {
            "driver_id": ids,
            "age_group": demo["age_group"].to_numpy(),
            "gender": demo["gender"].to_numpy(),
            "experience": demo["experience"].to_numpy(),
            "composite_score": composite.loc[ids].to_numpy(),
            "composite_label": np.where(y == 1, "high", "low"),
            "rf_prob_high_oof": oof,
            "rf_predicted": np.where(oof >= 0.5, "high", "low"),
            "rf_final_fit_predicted": np.where(final.predict(X) == 1, "high", "low"),
        }
    )
    pred["agree_with_composite"] = pred["rf_predicted"] == pred["composite_label"]
    pred.to_csv(FINAL_OUT / "driver_risk_classification.csv", index=False)

    overall = pd.DataFrame(
        [
            {
                "drivers": len(pred),
                "rf_high": int((pred.rf_predicted == "high").sum()),
                "rf_low": int((pred.rf_predicted == "low").sum()),
                "composite_high": int((pred.composite_label == "high").sum()),
                "composite_low": int((pred.composite_label == "low").sum()),
                "agree_with_composite": float(pred.agree_with_composite.mean()),
            }
        ]
    )
    overall.to_csv(FINAL_OUT / "overall_counts.csv", index=False)

    by_demo = pd.concat([breakdown(pred, d) for d in DEMO], ignore_index=True)
    by_demo.to_csv(FINAL_OUT / "counts_by_demographics.csv", index=False)

    crosstab = pd.crosstab([pred["age_group"], pred["gender"]], pred["rf_predicted"], margins=True)
    crosstab.to_csv(FINAL_OUT / "age_by_gender_crosstab.csv")

    tests = [chi_square(pred, d) for d in DEMO]
    summary = {
        "model": "random_forest",
        "feature_view": "behaviour, driver level",
        "nested_cv_accuracy_reproduced": reproduced,
        "nested_cv_accuracy_reported": 0.689,
        "final_fit": final_info,
        "overall": overall.iloc[0].to_dict(),
        "chi_square_tests_on_rf_predicted": tests,
        "note": "Demographics are descriptive only and were not model inputs. risk_nature not used.",
    }
    (FINAL_OUT / "final_rf_summary.json").write_text(json.dumps(summary, indent=2, default=str))

    print(json.dumps(summary, indent=2, default=str))
    print(by_demo.round(3).to_string(index=False))
    print(crosstab.to_string())


if __name__ == "__main__":
    main()
