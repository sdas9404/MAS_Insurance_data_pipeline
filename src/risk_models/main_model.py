"""Main model: random forest on driver behaviour features (68.9% nested-CV accuracy).

Saves the final forest fitted on all 300 drivers, with a model card and the high-risk profile.
The 68.9% is the nested-CV estimate for the tuning procedure (k and forest settings tuned inside each
fold). It is not an estimate for this single saved fit.

Outputs (data/experiments/low_density_1run_full/risk_models/main_model/):
    random_forest_main.joblib   fitted pipeline: impute -> scale -> select k features -> forest
    model_card.json             what the model is, its features, settings and accuracy
    feature_selection_counts.csv  features chosen across the 25 nested-CV folds
    feature_importances.csv     forest importances on the final fit
    high_risk_profile.csv       driver-level feature means for high- vs low-risk classifications
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.model_selection import GridSearchCV, StratifiedKFold

sys.path.insert(0, str(Path(__file__).resolve().parent))
from driver_risk_models import OUT, TRIPS, build_driver_table, make_label  # noqa: E402
from push_accuracy_models import POOL, RATE_COLS, SEED, driver_frame, make_pipe, make_specs  # noqa: E402

MAIN_OUT = OUT / "main_model"
K_GRID = [8, 10, 13, 17]


def main() -> None:
    MAIN_OUT.mkdir(parents=True, exist_ok=True)
    trips = pd.read_parquet(TRIPS).reset_index(drop=True)
    table = build_driver_table(trips)
    label, composite = make_label(table[RATE_COLS])
    X = driver_frame(trips)
    y = label.loc[X.index].to_numpy()

    est, grid = make_specs("driver", K_GRID)["random_forest"]
    gs = GridSearchCV(
        make_pipe(est),
        grid,
        cv=StratifiedKFold(n_splits=3, shuffle=True, random_state=SEED),
        scoring="accuracy",
        n_jobs=-1,
    )
    gs.fit(X, y)
    model = gs.best_estimator_
    joblib.dump(model, MAIN_OUT / "random_forest_main.joblib")

    mask = model.named_steps["select"].get_support()
    features = list(X.columns[mask])
    forest = model.named_steps["model"]
    importances = pd.DataFrame(
        {"feature": features, "importance": forest.feature_importances_}
    ).sort_values("importance", ascending=False)
    importances.to_csv(MAIN_OUT / "feature_importances.csv", index=False)

    folds = pd.read_csv(OUT / "push" / "push_fold_results.csv")
    rf_folds = folds[(folds.variant == "driver_kgrid") & (folds.model == "random_forest")]
    counts = pd.Series(
        [f for s in rf_folds.selected_features.dropna() for f in s.split(";")]
    ).value_counts().rename_axis("feature").reset_index(name="folds_selected_of_25")
    counts.to_csv(MAIN_OUT / "feature_selection_counts.csv", index=False)

    # High-risk profile: features of drivers the out-of-fold classification puts in each group.
    cls = pd.read_csv(OUT / "final_rf" / "driver_risk_classification.csv").set_index("driver_id")
    pool = X.copy()
    pool["rf_predicted"] = cls.loc[pool.index, "rf_predicted"]
    high = pool[pool.rf_predicted == "high"][POOL]
    low = pool[pool.rf_predicted == "low"][POOL]
    pooled_sd = np.sqrt((high.var(ddof=1) + low.var(ddof=1)) / 2)
    profile = pd.DataFrame(
        {
            "feature": POOL,
            "high_risk_mean": high.mean().to_numpy(),
            "low_risk_mean": low.mean().to_numpy(),
            "difference": (high.mean() - low.mean()).to_numpy(),
            "standardised_difference": ((high.mean() - low.mean()) / pooled_sd).to_numpy(),
            "in_final_model": [f in features for f in POOL],
        }
    ).sort_values("standardised_difference", key=lambda s: s.abs(), ascending=False)
    profile.to_csv(MAIN_OUT / "high_risk_profile.csv", index=False)

    card = {
        "name": "Driver behaviour risk model (main)",
        "model_type": "RandomForestClassifier (scikit-learn), inside a pipeline of median imputation, standard scaling and SelectKBest",
        "unit": "driver (one row per driver, features averaged or pooled across the driver's 10 trips)",
        "label": {
            "definition": "Composite of four exposure rates, each converted to a percentile rank and averaged. Drivers above the median composite are high risk (1), others low risk (0).",
            "rates": RATE_COLS,
            "counts": {"high": int(y.sum()), "low": int(len(y) - y.sum())},
            "limitation": "Behaviour proxy from simulated data. Not a crash or claims outcome.",
        },
        "features_candidate_pool": POOL,
        "features_selected_in_final_fit": features,
        "final_fit_hyperparameters": {
            k.replace("model__", ""): (v if not isinstance(v, np.generic) else v.item())
            for k, v in gs.best_params_.items()
            if k.startswith("model__")
        },
        "final_fit_selected_k": int(gs.best_params_["select__k"]),
        "accuracy": {
            "nested_cv_accuracy": 0.689,
            "nested_cv_sd": 0.053,
            "nested_cv_roc_auc": 0.739,
            "protocol": "Outer 5-fold CV repeated 5 times (25 folds). Inner 3-fold grid search on accuracy for k and forest settings inside each fold.",
            "note": "The 68.9% estimates the tuning procedure. It is not a test score for the saved fit, which was trained on all 300 drivers.",
        },
        "demographics": "Not used as model inputs. Used only to describe results.",
        "risk_nature": "Not used.",
        "training_data": "data/experiments/low_density_1run_full/engineered/trip_features_engineered_run_0001.parquet",
        "random_state": SEED,
        "usage": "joblib.load(...).predict_proba(X)[:, 1] >= 0.5 means high risk. X needs the 17 candidate-pool columns, in the same units as the training data.",
    }
    (MAIN_OUT / "model_card.json").write_text(json.dumps(card, indent=2, default=str))

    print(json.dumps({"features": features, "params": card["final_fit_hyperparameters"], "k": card["final_fit_selected_k"]}, indent=2))
    print(profile.round(3).to_string(index=False))
    print(counts.to_string(index=False))


if __name__ == "__main__":
    main()
