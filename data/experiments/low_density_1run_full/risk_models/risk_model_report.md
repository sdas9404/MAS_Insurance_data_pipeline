# Driver behaviour risk model: main report

**Reference model:** random forest, **68.9% nested cross-validated accuracy** (fold mean, SD 5.3 points, 25 outer folds). This report uses that model for every headline number. The other models are kept in section 9 for comparison, each with its own protocol.

Scripts: `src/risk_models/driver_risk_models.py` (label and first-run table), `src/risk_models/push_accuracy_models.py` (the 68.9% protocol), `src/risk_models/final_random_forest.py` (out-of-fold predictions and demographic counts), `src/risk_models/main_model.py` (saved model), `src/risk_models/compare_reference.py` (paired comparisons and sampling interval).
Data: `engineered/trip_features_engineered_run_0001.parquet`, from `low_density_1run_full`.

## 1. Summary

- **Model:** random forest. Inside each training fold, a 17-feature pool is cut to k features by an ANOVA F-test, with k in {8, 10, 13, 17} tuned. The final model, fitted on all 300 drivers, uses 10 features.
- **Accuracy:** 68.9% (fold mean), SD 5.3 points across 25 outer test folds. The SD measures spread between test folds, not uncertainty in the mean. For the mean, the 300-driver sampling interval is 63% to 74% (95%, section 6.1). Every fold scored at least 60.0%; the best fold scored 78.3%. ROC-AUC 0.74 (SD 0.05). Chance is 50%.
- **Label:** a median split of a composite of four driving-exposure rates, giving 150 high and 150 low risk. It is a proxy from simulated driving, not a crash or claims outcome.
- **Limits:** (1) 68.9% is the highest mean of 16 model–variant cells compared on the same drivers, so it is optimistic. The other models in this protocol are 0.3 to 1.1 points behind, within noise (section 6.8). (2) The label is noisy: its two halves agree on 60% of drivers. (3) Features and label are built from the same trip events. (4) There is one simulation run and no independent holdout.

## 2. Data

One simulation run at low traffic density: 300 drivers, 10 trips each, 3,000 trips. Features are built from each trip's per-step telemetry, then averaged or pooled across the driver's 10 trips.

## 3. Label

For each driver, four rates are pooled over all 10 trips. Each is total events divided by total exposure, not an average of per-trip rates.

| Rate | Definition |
|---|---|
| `ttc_low_fraction` | Share of samples with time-to-collision below 1.5 s |
| `short_headway_fraction` | Share of samples with time headway below the short-headway threshold |
| `harsh_kinematic_per_km` | Harsh acceleration plus hard braking events, per km driven |
| `above_limit_fraction` | Share of samples above the SUMO lane speed limit |

Each rate becomes a percentile rank across the 300 drivers (0 to 1). The four ranks are averaged into a composite. Drivers above the median composite (0.5125) are high risk; the rest are low risk.

- The composite ranges from 0.198 to 0.892. A quarter of drivers (75) lie within 0.045 of the median, so the cutoff falls in a dense region. Section 6.4 shows accuracy is lowest there.
- `above_limit_fraction` uses SUMO lane limits, which are marked unverified (`network_speed_status: unverified`). Dropping that component changes 13% of the labels (87% agreement).
- Split-half reliability is 60% agreement, Spearman 0.21, Spearman–Brown reliability 0.35 (section 6.5).

## 4. Features

### 4.1 Candidate pool (17 behaviour features)

Means are weighted by each trip's sample count. Lane changes are pooled per km. The consistency features are the standard deviation of each driver's trip-level values.

| Feature | Definition |
|---|---|
| `speed_mps_mean` | Mean speed |
| `median_speed_mps` | Median speed |
| `p95_speed_mps` | 95th-percentile speed |
| `speed_mps_max` | Highest speed reached |
| `accel_mps2_mean` | Mean acceleration |
| `positive_accel_mps2_mean` | Mean acceleration while speeding up |
| `braking_mps2_mean` | Mean braking while slowing down |
| `jerk_mps3_mean` | Mean jerk (signed) |
| `abs_jerk_mps3_mean` | Mean absolute jerk |
| `time_headway_s_mean` | Mean time gap to the vehicle ahead |
| `relative_speed_mps_mean` | Mean speed relative to the vehicle ahead |
| `lane_changes_per_km` | Lane changes per km |
| `sd_speed_mps_mean` | SD across trips of mean speed |
| `sd_braking_mps2_mean` | SD across trips of mean braking |
| `sd_abs_jerk_mps3_mean` | SD across trips of mean absolute jerk |
| `sd_time_headway_s_mean` | SD across trips of mean time headway |
| `sd_relative_speed_mps_mean` | SD across trips of mean relative speed |

### 4.2 Excluded

- Demographics (age group, gender, licence stage) and `risk_nature`.
- The simulator's configured settings (tau, sigma, speedFactor, accel).
- Traffic and route context: leader speed and presence, lane position, time loss, waiting ratio, route average speed, stopped fraction.
- Label ingredients: event counts and fractions, TTC and headway minima, speeding ratios, and braking and acceleration maxima. The script asserts that none of these enters the pool.

## 5. Model and procedure

- **Pipeline:** median imputation, standard scaling, SelectKBest (ANOVA F-test), then a random forest with 200 trees and seed 42.
- **Tuned inside each training fold** by an inner 3-fold CV scored on accuracy: k in {8, 10, 13, 17}; max_depth in {3, 5, unlimited}; min_samples_leaf in {1, 3, 5, 10}; max_features in {sqrt, 0.5}.
- **Outer evaluation:** stratified 5-fold CV repeated 5 times, giving 25 test folds of 60 drivers (30 high, 30 low). Test drivers are not used for tuning or feature selection.
- **Decision rule:** high risk when the predicted probability is at least 0.5.
- **Final model:** refitted on all 300 drivers with the same grid. It selects k = 10, max_depth 3, max_features sqrt, min_samples_leaf 3, with inner CV accuracy 71.3%. Saved as `main_model/random_forest_main.joblib`. Its in-sample agreement with the composite is 75%. That is optimistic and is not a performance estimate.

## 6. Results

### 6.1 Accuracy across the 25 outer folds

| Metric | Mean | SD | Min | Q1 | Median | Q3 | Max |
|---|---|---|---|---|---|---|---|
| Accuracy | 68.9% | 5.3 | 60.0% | 65.0% | 68.3% | 73.3% | 78.3% |
| Balanced accuracy | 68.9% | 5.3 | 60.0% | 65.0% | 68.3% | 73.3% | 78.3% |
| ROC-AUC | 0.74 | 0.05 | 0.59 | 0.72 | 0.74 | 0.78 | 0.81 |

Balanced accuracy equals accuracy because every test fold has 30 high and 30 low drivers.

**What ± means.** The ± values are the SD across the 25 test folds. They show how much accuracy varies from one 60-driver test set to another. They are not the uncertainty of the 68.9% mean. Treating the 300 drivers as independent draws, the standard error of the mean is 2.7 points and the 95% Wilson interval is 63.4% to 73.8% (`push/reference_uncertainty.json`).

### 6.2 k and features selected in each fold

- k selected: 10 (9 folds), 17 (7 folds), 8 (5 folds), 13 (4 folds).
- The ten most often selected features, out of 25 folds, are the ten features of the final model:

| Feature | Folds selected |
|---|---|
| `speed_mps_mean` | 25 |
| `median_speed_mps` | 25 |
| `p95_speed_mps` | 25 |
| `positive_accel_mps2_mean` | 25 |
| `braking_mps2_mean` | 25 |
| `abs_jerk_mps3_mean` | 25 |
| `sd_abs_jerk_mps3_mean` | 25 |
| `sd_speed_mps_mean` | 24 |
| `speed_mps_max` | 21 |
| `sd_braking_mps2_mean` | 20 |

The other seven pool features were selected in 7 to 11 folds each: `jerk_mps3_mean` and `sd_relative_speed_mps_mean` (11), `relative_speed_mps_mean` (9), `accel_mps2_mean` and `lane_changes_per_km` (8), `time_headway_s_mean` and `sd_time_headway_s_mean` (7).

### 6.3 Per-driver classification

Each driver's five out-of-fold probabilities (one per repeat) are averaged, so each driver gets one prediction.

| | Predicted high | Predicted low | Total |
|---|---|---|---|
| Composite high | 111 | 39 | 150 |
| Composite low | 50 | 100 | 150 |

- Agreement with the composite label: **70.3%**. Sensitivity 74.0%, specificity 66.7%, positive predictive value 68.9%, negative predictive value 71.9%.
- This is a different summary from the 68.9%. It uses one averaged prediction per driver, and averaging the five repeats smooths each prediction, so the agreement is higher. Quote 68.9% as the model's accuracy. Use the 70.3% and the counts above only to describe the per-driver classification.

### 6.4 Accuracy by distance from the cutoff

Using the averaged predictions in section 6.3.

| Distance from the median composite | Drivers | Accuracy | Furthest driver in group |
|---|---|---|---|
| Closest quarter | 75 | 42.7% | 0.045 |
| Second quarter | 75 | 69.3% | 0.095 |
| Third quarter | 75 | 78.7% | 0.156 |
| Furthest quarter | 75 | 90.7% | 0.379 |

Errors concentrate at the cutoff. The closest quarter is below chance. The composite is split at its median, so small differences in the four rates decide which side a driver falls. Labels are least reliable where the classifier is least accurate.

### 6.5 Label reliability

- Split-half agreement (odd versus even trips): 60% (chance 50%).
- Split-half Spearman correlation of the composites: 0.21.
- Spearman–Brown reliability of the full label: 0.35.

The 68.9% accuracy is higher than this reliability suggests. The split-half check compares odd and even trips, so the disagreement it measures is trip-to-trip noise in the label. The features are built from the same trips, so a model can pick up some of that noise. Part of the score may therefore reflect shared trip events rather than prediction of a separate outcome. This has not been tested (section 7, item 4).

### 6.6 Features in the final model

Impurity importance from the forest fitted on all 300 drivers. The values sum to 1.

| Feature | Importance |
|---|---|
| `speed_mps_max` | 0.199 |
| `braking_mps2_mean` | 0.141 |
| `positive_accel_mps2_mean` | 0.135 |
| `p95_speed_mps` | 0.114 |
| `speed_mps_mean` | 0.105 |
| `abs_jerk_mps3_mean` | 0.089 |
| `median_speed_mps` | 0.073 |
| `sd_speed_mps_mean` | 0.061 |
| `sd_abs_jerk_mps3_mean` | 0.045 |
| `sd_braking_mps2_mean` | 0.039 |

`braking_mps2_mean` and `positive_accel_mps2_mean` correlate at 0.99 across drivers (r = 0.992), so the forest splits credit between near-duplicates. Importance shows which features the forest used. It does not show which behaviours cause risk.

### 6.7 Demographic breakdown (descriptive only)

Counts use the averaged predictions in section 6.3. They describe the simulator's configuration. They are not model inputs and should not be used for pricing.

| Group | Drivers | Predicted high | Predicted low | High share |
|---|---|---|---|---|
| Young (16–24) | 37 | 25 | 12 | 68% |
| Middle (25–64) | 205 | 112 | 93 | 55% |
| Older (65+) | 58 | 24 | 34 | 41% |
| Female | 145 | 72 | 73 | 50% |
| Male | 155 | 89 | 66 | 57% |
| G (full licence) | 257 | 136 | 121 | 53% |
| G1 | 20 | 14 | 6 | 70% |
| G2 | 23 | 11 | 12 | 48% |

Chi-square tests on the predicted class: age p = 0.039, which does not survive the Bonferroni threshold of 0.017 for three tests; gender p = 0.22; licence stage p = 0.28 (approximate, since some expected counts are small). Full breakdown and age-by-gender table: `final_rf/final_rf_report.md`.

### 6.8 Is the random forest the most accurate model?

On mean accuracy, yes. Of the 16 model–variant cells in the push run, the reference has the highest mean (68.9%). Within the same driver-level, tuned-k protocol:

| Model | Mean accuracy | RF minus model, mean (points) | SD of difference (points) | Folds RF higher / tied / lower | Paired t-test p (optimistic) |
|---|---|---|---|---|---|
| Logistic regression | 67.9% | +1.00 | 3.4 | 13 / 7 / 5 | 0.16 |
| RBF SVM | 67.8% | +1.07 | 2.4 | 11 / 9 / 5 | 0.04 |
| Ensemble (soft vote) | 68.6% | +0.27 | 2.5 | 9 / 8 / 8 | 0.60 |

Source: `push/paired_comparisons.csv`. Each fold has 60 test drivers, so accuracy moves in steps of 1.7 points and ties are common. The p-values treat the 25 folds as independent. They are not, because every fold reuses the same 300 drivers, so they are optimistic. Read with that caveat, the random forest has the highest mean. Its leads over logistic regression (1.0 points) and over the ensemble (0.3 points) are within noise. The SVM gap (1.1 points) has the smallest p-value, but the random forest is higher in only 11 of 25 folds, against 5 lower and 9 tied, so it is not firm either.

## 7. Limitations

1. **Selection.** 68.9% is the highest mean of 16 model–variant cells compared in the push run (section 9.1), so the reported figure is optimistic. The other cells range from 65.4% to 68.6%. The nearest is the soft-vote ensemble, 0.3 points behind. Logistic regression, the best single non-forest model, is 1.0 points behind. Both gaps are within noise (section 6.8).
2. **No holdout.** There is one simulation run of 300 drivers. No independent data have been used to test the model.
3. **Noisy label.** Reliability is 0.35, and drivers near the cutoff are close to arbitrary (section 6.4).
4. **Shared inputs.** Speed and braking features overlap with the label's harsh-kinematics and speeding components. No ablation without these features has been saved, so how much of the 68.9% depends on them is not measured.
5. **Speed includes stopped time.** About a quarter of each driver's sampled time is spent stopped: a mean of 24.5% for the low-risk group and 22.6% for the high-risk group, by composite label. Speed features therefore partly reflect time stopped in traffic, and the model does not separate the two.
6. **Speeding uses unverified limits.** Dropping the speeding component changes 13% of the labels.
7. **Demographics are descriptive.** The group differences come from the simulator's settings. They are not evidence about real drivers.
8. **Not a real-world score.** The data are simulated and uncalibrated. Nothing here estimates crash rates or premiums.

## 8. Reproduce

Run these in order from the project root. Each writes into `risk_models/`.

```bash
.venv/bin/python src/risk_models/driver_risk_models.py
.venv/bin/python src/risk_models/push_accuracy_models.py
.venv/bin/python src/risk_models/compare_reference.py
.venv/bin/python src/risk_models/final_random_forest.py
.venv/bin/python src/risk_models/main_model.py
```

`push_accuracy_models.py` runs the nested CV for all 16 cells and takes a long time.

## 9. Other models (kept for comparison, not the reference)

Each table gives its own protocol. Do not combine these numbers with the reference.

### 9.1 Same protocol as the reference (push run, 25 outer folds, 17-feature pool)

Source: `push/push_metrics.csv`. Accuracy is mean ± SD (%). AUC is the mean ROC-AUC.

| Variant | Logistic regression | RBF SVM | Random forest | Ensemble (soft vote) |
|---|---|---|---|---|
| Driver level, k tuned (reference) | 67.9 ± 5.1 (AUC 0.71) | 67.8 ± 4.4 (AUC 0.72) | **68.9 ± 5.3 (AUC 0.74)** | 68.6 ± 4.4 (AUC 0.74) |
| Driver level, k = 8 | 67.9 ± 4.5 (AUC 0.69) | 67.8 ± 4.1 (AUC 0.70) | 66.8 ± 4.0 (AUC 0.70) | 67.7 ± 4.1 (AUC 0.71) |
| Trip level, k tuned | 66.5 ± 6.0 (AUC 0.71) | 66.1 ± 6.3 (AUC 0.70) | 67.3 ± 5.5 (AUC 0.73) | 68.0 ± 6.4 (AUC 0.72) |
| Trip level, k = 8 | 66.9 ± 6.1 (AUC 0.72) | 66.5 ± 6.4 (AUC 0.70) | 65.4 ± 6.6 (AUC 0.72) | 68.1 ± 6.1 (AUC 0.72) |

Trip-level variants train on trip rows and average each driver's trip probabilities before scoring. The SVM score is a sigmoid of its decision function, not a probability. Details: `push/push_report.md`.

### 9.2 Tuned models with 8 fixed features (earlier run)

Source: `tuned/tuned_model_metrics.csv`, `tuned/tuned_report.md`. Protocol: 13 behaviour features, SelectKBest with k = 8 inside each fold, inner 3-fold tuning, outer 5 × 5 CV (25 folds).

| Model | Accuracy (%) | ROC-AUC |
|---|---|---|
| Logistic regression | 63.4 ± 5.6 | 0.67 ± 0.06 |
| Random forest | 61.9 ± 6.4 | 0.66 ± 0.07 |
| SVM (RBF) | 61.7 ± 6.1 | 0.66 ± 0.07 |
| Gradient boosting | 61.7 ± 5.4 | 0.64 ± 0.06 |
| k-nearest neighbours | 58.8 ± 6.9 | 0.62 ± 0.07 |

### 9.3 First run, 13 features with fixed settings (earlier run)

Source: `model_metrics.csv`, `driver_risk_predictions.csv`, `run_summary.json`. Protocol: 13 behaviour features, no feature selection, fixed settings with no tuning (logistic regression C = 1; random forest 300 trees, min_samples_leaf 3; gradient boosting 150 trees, depth 2). Stratified 5-fold CV repeated 10 times (50 folds).

| Model | Accuracy (%) | ROC-AUC |
|---|---|---|
| Logistic regression | 63.2 ± 5.4 | 0.69 ± 0.06 |
| Random forest | 59.6 ± 5.4 | 0.65 ± 0.06 |
| Gradient boosting | 57.1 ± 6.0 | 0.62 ± 0.06 |
| Majority-class baseline | 50.0 | 0.50 |

An earlier version of this run included traffic and route features. They were removed to keep the models behaviour-only.

## 10. Files

Reference model:
- `push/push_metrics.csv` and `push/push_fold_results.csv`: all 25 folds for every variant, with selected k, features and settings.
- `push/paired_comparisons.csv` and `push/reference_uncertainty.json`: paired fold differences against the other models, and the sampling interval for the reference (sections 6.1 and 6.8).
- `push/reliability.json`: split-half check of the label.
- `final_rf/driver_risk_classification.csv`: one row per driver, with composite score, averaged out-of-fold probability, prediction and demographics.
- `final_rf/overall_counts.csv`, `counts_by_demographics.csv`, `age_by_gender_crosstab.csv`, `final_rf_summary.json`.
- `main_model/random_forest_main.joblib`, `model_card.json`, `feature_importances.csv`, `feature_selection_counts.csv`, `high_risk_profile.csv`.

Companion reports: `final_rf/final_rf_report.md` (demographic detail) and `push/push_report.md` (comparison run).

Earlier runs: `driver_features_and_label.csv` (features and label for all drivers, also used by the pricing scripts), `driver_risk_predictions.csv`, `model_metrics.csv`, `run_summary.json`, and everything in `tuned/`.
