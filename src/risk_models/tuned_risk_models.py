"""Tuned driver behaviour risk models with 8 selected features.

Uses the label and behaviour feature pool from driver_risk_models.py (behaviour only; no
demographics, configured simulator parameters, risk_nature or traffic/route context).

Design
    Features: SelectKBest (ANOVA F-test) keeps 8 of the 13 behaviour features, chosen inside
              each training fold so the selection never sees the test fold.
    Models:   logistic regression, RBF SVM, k-nearest neighbours, random forest, gradient boosting.
    Tuning:   GridSearchCV over each model's hyperparameters, inner 3-fold CV, scored by accuracy.
    Final accuracy: nested CV. The outer loop (5-fold, 5 repeats = 25 folds) tests each tuned
              model on drivers it never saw during tuning or feature selection.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.feature_selection import SelectKBest, f_classif
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, balanced_accuracy_score, roc_auc_score
from sklearn.model_selection import GridSearchCV, RepeatedStratifiedKFold, StratifiedKFold
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

sys.path.insert(0, str(Path(__file__).resolve().parent))
from driver_risk_models import (  # noqa: E402
    BEHAVIOUR_FEATURES,
    OUT,
    TRIPS,
    build_driver_table,
    make_label,
)

SEED = 42
N_FEATURES = 8
OUTER_SPLITS = 5
OUTER_REPEATS = 5
INNER_SPLITS = 3
TUNED_OUT = OUT / "tuned"


def make_pipeline(estimator) -> Pipeline:
    return Pipeline(
        [
            ("impute", SimpleImputer(strategy="median")),
            ("scale", StandardScaler()),
            ("select", SelectKBest(score_func=f_classif, k=N_FEATURES)),
            ("model", estimator),
        ]
    )


MODEL_SPECS = {
    "logistic_regression": (
        LogisticRegression(max_iter=5000, random_state=SEED),
        {"model__C": np.logspace(-3, 2, 6), "model__class_weight": [None, "balanced"]},
    ),
    "svm_rbf": (
        SVC(kernel="rbf", random_state=SEED),
        {"model__C": np.logspace(-2, 2, 5), "model__gamma": ["scale", 0.01, 0.1, 1.0]},
    ),
    "knn": (
        KNeighborsClassifier(),
        {"model__n_neighbors": [5, 11, 15, 21, 31], "model__weights": ["uniform", "distance"]},
    ),
    "random_forest": (
        RandomForestClassifier(n_estimators=200, random_state=SEED),
        {
            "model__max_depth": [3, 5, None],
            "model__min_samples_leaf": [1, 3, 5, 10],
            "model__max_features": ["sqrt", 0.5],
        },
    ),
    "gradient_boosting": (
        GradientBoostingClassifier(random_state=SEED),
        {
            "model__n_estimators": [50, 100, 200],
            "model__learning_rate": [0.03, 0.1],
            "model__max_depth": [1, 2, 3],
        },
    ),
}


def main() -> None:
    TUNED_OUT.mkdir(parents=True, exist_ok=True)
    trips = pd.read_parquet(TRIPS)
    table = build_driver_table(trips)
    label, composite = make_label(table[["ttc_low_fraction", "short_headway_fraction",
                                         "harsh_kinematic_per_km", "above_limit_fraction"]])
    X = table[BEHAVIOUR_FEATURES].astype(float).reset_index(drop=True)
    y = label.to_numpy()

    outer = RepeatedStratifiedKFold(n_splits=OUTER_SPLITS, n_repeats=OUTER_REPEATS, random_state=SEED)
    splits = list(outer.split(X, y))

    fold_rows, feature_rows = [], []
    model_names = list(MODEL_SPECS) + ["majority_class_baseline"]

    for fold_idx, (tr, te) in enumerate(splits):
        repeat = fold_idx // OUTER_SPLITS
        fold = fold_idx % OUTER_SPLITS
        inner = StratifiedKFold(n_splits=INNER_SPLITS, shuffle=True, random_state=SEED)
        X_tr, X_te = X.iloc[tr], X.iloc[te]
        y_tr, y_te = y[tr], y[te]

        for name in model_names:
            if name == "majority_class_baseline":
                model = DummyClassifier(strategy="most_frequent").fit(X_tr, y_tr)
                best_params = {}
                selected = []
            else:
                estimator, grid = MODEL_SPECS[name]
                search = GridSearchCV(
                    make_pipeline(estimator),
                    param_grid=grid,
                    cv=inner,
                    scoring="accuracy",
                    refit=True,
                )
                search.fit(X_tr, y_tr)
                model = search.best_estimator_
                best_params = {k.replace("model__", ""): v for k, v in search.best_params_.items()}
                mask = model.named_steps["select"].get_support()
                selected = list(np.array(BEHAVIOUR_FEATURES)[mask])
                for feat in selected:
                    feature_rows.append({"model": name, "repeat": repeat, "fold": fold, "feature": feat})

            pred = model.predict(X_te)
            score = model.predict_proba(X_te)[:, 1] if hasattr(model, "predict_proba") else model.decision_function(X_te)
            fold_rows.append(
                {
                    "model": name,
                    "repeat": repeat,
                    "fold": fold,
                    "accuracy": accuracy_score(y_te, pred),
                    "balanced_accuracy": balanced_accuracy_score(y_te, pred),
                    "roc_auc": roc_auc_score(y_te, score) if len(np.unique(y_te)) > 1 else np.nan,
                    "best_params": json.dumps(best_params, default=str),
                    "selected_features": ";".join(selected),
                }
            )
        print(f"fold {fold_idx + 1}/{len(splits)} done", flush=True)

    folds = pd.DataFrame(fold_rows)
    folds.to_csv(TUNED_OUT / "tuned_fold_results.csv", index=False)

    metrics = (
        folds.groupby("model")
        .agg(
            accuracy_mean=("accuracy", "mean"),
            accuracy_sd=("accuracy", "std"),
            balanced_accuracy_mean=("balanced_accuracy", "mean"),
            roc_auc_mean=("roc_auc", "mean"),
            roc_auc_sd=("roc_auc", "std"),
            n_folds=("accuracy", "size"),
        )
        .reindex(model_names)
        .reset_index()
    )
    metrics.to_csv(TUNED_OUT / "tuned_model_metrics.csv", index=False)

    pd.DataFrame(feature_rows).groupby(["model", "feature"]).size().rename("folds_selected").reset_index().sort_values(
        ["model", "folds_selected"], ascending=[True, False]
    ).to_csv(TUNED_OUT / "selected_feature_frequency.csv", index=False)

    # Most common hyperparameters per model across outer folds.
    param_rows = []
    for name in MODEL_SPECS:
        sub = folds[folds.model == name]["best_params"].value_counts()
        for params, count in sub.items():
            param_rows.append({"model": name, "best_params": params, "folds": int(count)})
    pd.DataFrame(param_rows).to_csv(TUNED_OUT / "best_params_by_fold.csv", index=False)

    print(metrics.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
