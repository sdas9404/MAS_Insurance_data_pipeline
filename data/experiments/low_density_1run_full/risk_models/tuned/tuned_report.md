# Tuned driver behaviour risk models (8 features)

**Status:** earlier run with 8 fixed features, kept for comparison. The reference model is the 68.9% random forest, described in [../risk_model_report.md](../risk_model_report.md).

Script: `src/risk_models/tuned_risk_models.py`
Label and behaviour pool: as in `risk_model_report.md` (median split of the four-family composite, 150 high / 150 low, 300 drivers).

## Design

- **Features:** 8 of the 13 behaviour features, chosen by an ANOVA F-test (SelectKBest) inside each training fold.
- **Models:** logistic regression, RBF SVM, k-nearest neighbours, random forest, gradient boosting.
- **Tuning:** grid search over each model's hyperparameters with an inner 3-fold CV, scored on accuracy.
- **Final accuracy:** outer 5-fold CV repeated 5 times (25 folds). Each tuned model is tested on drivers it never saw during tuning or feature selection.
- **Runtime:** about 4 minutes.

## Final accuracies

| Model | Accuracy (mean ± SD, 25 folds) | Balanced accuracy | ROC-AUC |
|---|---|---|---|
| Logistic regression | **0.634 ± 0.056** | 0.634 | **0.675 ± 0.058** |
| Random forest | 0.619 ± 0.064 | 0.619 | 0.661 ± 0.073 |
| SVM (RBF) | 0.617 ± 0.061 | 0.617 | 0.663 ± 0.074 |
| Gradient boosting | 0.617 ± 0.054 | 0.617 | 0.641 ± 0.063 |
| k-nearest neighbours | 0.588 ± 0.069 | 0.588 | 0.624 ± 0.069 |
| Majority-class baseline | 0.500 | 0.500 | 0.500 |

## The 8 selected features

Selected in all 25 folds, for every model:
1. `speed_mps_mean`
2. `median_speed_mps`
3. `p95_speed_mps`
4. `speed_mps_max`
5. `braking_mps2_mean`
6. `positive_accel_mps2_mean`
7. `abs_jerk_mps3_mean` (selected in 22 of 25 folds)
8. `relative_speed_mps_mean` (selected in 24 of 25 folds)

The five dropped behaviour features are `accel_mps2_mean`, `accel_mps2_max`, `jerk_mps3_mean`, `time_headway_s_mean` and `lane_changes_per_km`. Note that the chosen set is mostly speed and braking features, and some overlap with the label's harsh-kinematics and speeding components.

## Selected hyperparameters (most common across folds)

| Model | Most common setting | Folds |
|---|---|---|
| Logistic regression | C varies (0.001, 1, 10 most common), no class weighting | 7 / 25 for C = 10 |
| SVM (RBF) | C = 10, gamma = 0.01 | 8 / 25 |
| k-nearest neighbours | k = 31, uniform weights | 11 / 25 |
| Random forest | max_depth 3 or 5, min_samples_leaf 10, max_features sqrt | 5 / 25 |
| Gradient boosting | learning rate 0.03, max_depth 1, 50 trees | 17 / 25 |

Full per-fold settings: `best_params_by_fold.csv`. Per-fold results: `tuned_fold_results.csv`. Feature selection counts: `selected_feature_frequency.csv`.

## Comparison with the untuned 13-feature models

| Model | 13 features, untuned | 8 features, tuned |
|---|---|---|
| Logistic regression | 0.632 | 0.634 |
| Random forest | 0.596 | 0.619 |
| Gradient boosting | 0.571 | 0.617 |

Tuning and feature selection changed little for logistic regression. The gains for random forest and gradient boosting are about 2 and 5 points. All gaps between the top models are within one SD (about ±6 points), so the ranking is not reliable with 300 drivers.

## Caveats

- The label is a behaviour-based proxy, not a crash or claims outcome.
- Speed and braking features overlap with the label's harsh-kinematics and speeding components, so some accuracy may come from the label's own inputs.
- Speeding uses lane limits the run marks as unverified.
- Accuracy is measured against a 50% baseline on a balanced split.
