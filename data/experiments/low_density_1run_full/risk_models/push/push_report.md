# Push accuracy: driver behaviour risk models

Script: `src/risk_models/push_accuracy_models.py`
Data: 300 drivers, 3,000 trips (low_density_1run_full). Label: median split of the four-family composite (150 high / 150 low), as in `risk_model_report.md`.

**Status:** comparison run. The reference model is the 68.9% random forest, described in [../risk_model_report.md](../risk_model_report.md). The other rows are kept for comparison. The distance table in `accuracy_by_distance.csv` is for the logistic regression, not the reference model.

## Label reliability (read this first)

| Check | Result |
|---|---|
| Split-half label agreement (odd vs even trips) | 60% (chance 50%) |
| Split-half Spearman correlation of composites | 0.21 |
| Spearman-Brown estimate of full-label reliability | 0.35 |
| Accuracy of untuned 13-feature logistic regression, drivers closest to the median | 43% |
| … next quartile | 57% |
| … third quartile | 65% |
| … furthest quartile | 87% |

The label is noisy. Its two halves agree on only 60% of drivers, and most errors come from drivers near the cutoff.

## Results (nested CV: 25 outer folds, accuracy at driver level)

Driver-level variants use 300 rows. Trip-level variants train on 3,000 trips and average the trip probabilities for each driver.

| Variant | Logistic regression | RBF SVM | Random forest | Ensemble (soft vote) |
|---|---|---|---|---|
| Driver-level, k tuned in {8,10,13,17} | 67.9 ± 5.1% (AUC 0.71) | 67.8 ± 4.4% (AUC 0.72) | **68.9 ± 5.3%** (AUC 0.74) | **68.6 ± 4.4%** (AUC 0.74) |
| Driver-level, fixed k = 8 | 67.9 ± 4.5% (AUC 0.70) | 67.8 ± 4.1% (AUC 0.70) | 66.8 ± 4.0% (AUC 0.70) | 67.7 ± 4.1% (AUC 0.71) |
| Trip-level, k tuned in {8,10,13,17} | 66.5 ± 6.0% (AUC 0.71) | 66.1 ± 6.3% (AUC 0.70) | 67.3 ± 5.5% (AUC 0.73) | 68.0 ± 6.4% (AUC 0.72) |
| Trip-level, fixed k = 8 | 66.9 ± 6.1% (AUC 0.72) | 66.5 ± 6.4% (AUC 0.70) | 65.4 ± 6.6% (AUC 0.73) | 68.1 ± 6.1% (AUC 0.72) |

The 68–70% target is reached only in some cells: the driver-level tuned-k variant, and the trip-level ensemble. The best single number, 68.9% for random forest, is the highest of 16 cells, so it is optimistically biased.

## Features selected (driver-level, tuned k)

Selected in 24–25 of 25 folds for every model: `speed_mps_mean`, `median_speed_mps`, `p95_speed_mps`, `positive_accel_mps2_mean`, `braking_mps2_mean`, `abs_jerk_mps3_mean`, `sd_abs_jerk_mps3_mean` and `sd_speed_mps_mean` (the last two are driver-consistency features). Speed and braking dominate.

## Caveats

- **Accuracy is above the label's split-half reliability.** The full label is estimated to have reliability of about 0.35, and its halves agree 60% of the time. The most likely explanation is that the features and the label come from the same trip events, so some of the score may reflect shared measurement rather than prediction of a separate outcome. No ablation without the kinematic and speed features has been saved, so this is untested.
- **Selection bias.** The three models were chosen from the previous run by fold-mean ROC-AUC. Four variants were then compared on the same 300 drivers, so the best cell is optimistically biased. The gaps between variants are smaller than one SD (about ±4–6 points).
- **No independent holdout.** Only one simulation run exists for this experiment, so these numbers cannot be checked on fresh drivers.
- **SVM score.** SVM has no probability output, so its score is a sigmoid of the decision function. The ensemble averages that with the other models' probabilities.
- **Speeding component.** The label's speeding part uses lane limits marked unverified. Dropping it changes 13% of labels.

## Files

- `push_metrics.csv`: summary per variant and model
- `push_fold_results.csv`: every fold, with selected k, features and hyperparameters
- `reliability.json`: split-half check
- `accuracy_by_distance.csv`: accuracy by distance from the cutoff
- `run.log`: run output
