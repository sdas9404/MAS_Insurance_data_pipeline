# Selected model: random forest, driver risk classification

**Status:** companion to the main report, [../risk_model_report.md](../risk_model_report.md). This file holds the out-of-fold classification and demographic breakdown for the reference model.

Script: `src/risk_models/final_random_forest.py`
Model: random forest on driver behaviour features, driver level, number of features tuned in {8, 10, 13, 17}.
Nested-CV accuracy: **68.9%** (reproduced at 68.87%; 25 outer folds, ± 5.3 points SD).

Demographics were used only to describe the results. They were not model inputs. `risk_nature` was not used.

## Overall counts

| | High risk | Low risk |
|---|---|---|
| Random forest (out-of-fold, 300 drivers) | 161 | 139 |
| Composite label (median split) | 150 | 150 |

The averaged out-of-fold predictions agree with the composite label for 70.3% of drivers. This is a per-driver summary, not the model's accuracy. The accuracy is 68.9% (fold mean, nested CV); see [../risk_model_report.md](../risk_model_report.md), section 6.3.

## By demographics

Random forest counts are out-of-fold. "Composite high" is the label used to train the models.

| Group | Drivers | RF high | RF low | RF high share | Composite high | Agreement with composite |
|---|---|---|---|---|---|---|
| **Age group** | | | | | | |
| Young | 37 | 25 | 12 | 68% | 21 | 68% |
| Middle | 205 | 112 | 93 | 55% | 100 | 72% |
| Old | 58 | 24 | 34 | 41% | 29 | 67% |
| **Gender** | | | | | | |
| Female | 145 | 72 | 73 | 50% | 64 | 71% |
| Male | 155 | 89 | 66 | 57% | 86 | 70% |
| **Licence stage** | | | | | | |
| G (full) | 257 | 136 | 121 | 53% | 130 | 70% |
| G1 | 20 | 14 | 6 | 70% | 11 | 65% |
| G2 | 23 | 11 | 12 | 48% | 9 | 74% |

Age by gender:

| Age | Gender | Drivers | RF high | RF low |
|---|---|---|---|---|
| Young | F | 17 | 12 | 5 |
| Young | M | 20 | 13 | 7 |
| Middle | F | 100 | 45 | 55 |
| Middle | M | 105 | 67 | 38 |
| Old | F | 28 | 15 | 13 |
| Old | M | 30 | 9 | 21 |

## Significance (chi-square, RF predicted class)

| Dimension | p-value | Notes |
|---|---|---|
| Age group | 0.039 | Does not survive a correction for three tests (Bonferroni threshold 0.017) |
| Gender | 0.22 | No evidence of a difference |
| Licence stage | 0.28 | Approximate. Expected counts are small for G1 and G2 |

## Caveats

- **The demographic differences come from the simulator.** The configuration gives younger drivers, male drivers and newer licence holders different driving parameters, so their behaviour differs by design. These results show what the simulator was set up to produce. They are not evidence about real drivers, and they should not be used for pricing.
- **Some groups are small.** Young drivers number 37, older 58, and licence stages G1 and G2 20 and 23. Shares in those groups move by several points with a single driver.
- **The model's age pattern differs from the label's.** The forest flags 68% of young drivers as high risk, against 57% under the composite label. For older drivers it flags 41%, against 50% under the label.
- **Tuning and final fit.** The final forest, fitted on all drivers, selected 10 features with depth 3. Its ten features are the ten most often selected across the 25 folds (main report, section 6.2). Its in-sample agreement with the composite label is 75%, which is optimistic.
- **The earlier caveats still apply.** The label is noisy (split-half agreement 60%), the features share measurements with the label, and the 68.9% is optimistically biased.

## Files

- `driver_risk_classification.csv`: one row per driver, with demographics, composite label, out-of-fold probability and predicted class
- `overall_counts.csv`
- `counts_by_demographics.csv`
- `age_by_gender_crosstab.csv`
- `final_rf_summary.json`: final model settings, tests and reproduction check
