# Driver behaviour risk models: low_density_1run_full

Script: `src/risk_models/driver_risk_models.py`
Data: `engineered/trip_features_engineered_run_0001.parquet` (300 drivers, 10 trips each, 3,000 trips)

## Features used for classification

The models use 13 driver-behaviour features. Each is averaged across a driver's 10 trips, except lane changes, which is pooled as lane changes divided by total km.

| Group | Feature | What it measures |
|---|---|---|
| Speed choice | `speed_mps_mean` | Average speed |
| | `median_speed_mps` | Typical speed |
| | `p95_speed_mps` | Speed at the fast end of the range |
| | `speed_mps_max` | Highest speed reached |
| Acceleration and braking control | `accel_mps2_mean` | Average acceleration |
| | `accel_mps2_max` | Strongest acceleration |
| | `positive_accel_mps2_mean` | Average acceleration while speeding up |
| | `braking_mps2_mean` | Average braking while slowing down |
| | `jerk_mps3_mean` | Average change in acceleration |
| | `abs_jerk_mps3_mean` | Average size of jerk, regardless of direction |
| Following distance and approach | `time_headway_s_mean` | Time gap to the vehicle ahead |
| | `relative_speed_mps_mean` | Speed relative to the vehicle ahead |
| Lane use | `lane_changes_per_km` | Lane changes per km driven |

**Excluded on purpose:**
- Demographics (age group, gender, licence stage). Not used in any model.
- The simulator's configured driver settings (tau, sigma, speedFactor, accel). Not used in any model.
- `risk_nature`. Not used anywhere.
- Traffic and route context: leader speed, leader presence, lane position, time loss, waiting, and route average speed. These describe the road and traffic, not the driver.
- The label's own ingredients: counts, fractions, per-km event rates, sample counts, and TTC and headway minima.

## How drivers are labelled high or low risk

1. For each driver, compute four pooled exposure rates from all 10 trips. Pooled means total events divided by total exposure, not an average of per-trip rates.
   - Low-TTC fraction: share of samples with time-to-collision below 1.5 s
   - Short-headway fraction: share of samples with time headway below the short-headway threshold
   - Harsh kinematics per km: (harsh acceleration events + hard braking events) per km driven
   - Above-lane-limit fraction: share of samples above the lane speed limit
2. Convert each rate to a percentile rank across the 300 drivers, so each runs from 0 to 1.
3. Average the four ranks into a composite score between 0 and 1.
4. Drivers with a composite above the median (0.5125) are **high risk (1)**. The rest are **low risk (0)**. This gives 150 high and 150 low.

The composite separates the two groups cleanly. The highest low-risk score is 0.5104 and the lowest high-risk score is 0.5146, so no driver sits near the cutoff.

These labels are a proxy built from simulated driving behaviour. They are not crash or claims outcomes.

## Models and evaluation

Three algorithms, each trained on the 13 behaviour features, plus a majority-class baseline. Evaluation is stratified repeated 5-fold CV (10 repeats, seed 42, 50 folds). Scalers and imputers are fitted inside each fold. A driver is predicted high risk when the predicted probability is at least 0.5.

## Results

| Model | Accuracy | Balanced accuracy | ROC-AUC | Out-of-fold TN / FP / FN / TP |
|---|---|---|---|---|
| Majority-class baseline | 0.500 ± 0.000 | 0.500 | 0.500 | 150 / 0 / 150 / 0 |
| Logistic regression | **0.632 ± 0.054** | 0.632 ± 0.054 | **0.692 ± 0.059** | 97 / 53 / 58 / 92 |
| Random forest | 0.596 ± 0.054 | 0.596 ± 0.054 | 0.648 ± 0.058 | 92 / 58 / 64 / 86 |
| Gradient boosting | 0.571 ± 0.060 | 0.571 ± 0.060 | 0.621 ± 0.057 | 86 / 64 / 65 / 85 |

Full metrics: `model_metrics.csv`. Per-driver probabilities and predictions: `driver_risk_predictions.csv`. Driver features and labels: `driver_features_and_label.csv`. Run settings: `run_summary.json`.

### Model summaries

- **Logistic regression:** 63.2% accuracy, AUC 0.69. Best of the three. A linear model does well here, so a simple rule may capture most of the signal.
- **Random forest:** 59.6% accuracy, AUC 0.65. Weaker than logistic regression. With only 300 drivers, it has little data to learn interactions from.
- **Gradient boosting:** 57.1% accuracy, AUC 0.62. Weakest. Same small-sample issue.

Accuracy is measured against a 50% baseline. Each SD is about ±5–6 points, so the gap between logistic regression and gradient boosting is only about one SD.

## Caveats

- **Earlier results are superseded.** The first version of this report scored 67% with the best model. That version also used traffic and route context features (leader speed, lane position, waiting, time loss). Those were dropped to keep the models behaviour-only, which lowered accuracy by about 4 points. The drop suggests some of the earlier signal came from route and traffic conditions rather than driver behaviour.
- **Some features overlap with the label.** Braking, acceleration and speed features are close to the harsh-kinematics and speeding components of the label. The models could partly be recovering the label's own inputs.
- **Speeding depends on unverified lane limits.** The run's `network_speed_status` is `unverified`. Dropping the speeding component changes 13% of the labels (87% agreement).
- **Small sample.** 300 drivers from one simulation run. Treat the differences between models as tentative.
- **Not a real-world risk score.** The data is simulated and uncalibrated. The repo docs say it does not validate crash prediction, insurance pricing or a real-world risk score.

## Environment

scikit-learn 1.9.1 is installed in `.venv` but not listed in `requirements.txt`, which is UTF-16 encoded and was left unchanged.
