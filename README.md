# Synthetic driving telemetry (SUMO)

The simulator drives 300 synthetic drivers, 10 trips each, on a mapped London network around Western University. It records per-step telemetry and trip summaries. The driver settings are exploratory and uncalibrated, so the outputs support pipeline work and candidate indicators, not real-world risk claims.

## Documents

- [methodology.md](docs/methodology.md): how the data are generated and measured.
- [experiment_report.md](docs/experiment_report.md): results of the current run.
- [data_interpretation.md](docs/data_interpretation.md): what the outputs can and cannot support.
- [driver_parameter_literature.md](docs/driver_parameter_literature.md) and [driver_parameter_adjustments.md](docs/driver_parameter_adjustments.md): evidence and arithmetic for the driver parameters.
- [population_demographics_review.md](docs/population_demographics_review.md): demographic targets.

## Current experiment

`data/experiments/low_density_1run_full`: one run, seed 1001, 3,000 driver trips, low background traffic, 8-hour cap.

Downstream analysis is not part of the simulator. Driver risk models are in `src/risk_models/`, with outputs in `data/experiments/low_density_1run_full/risk_models/`. Pricing is in `src/pricing/`.

## Requirements

- SUMO 1.28.0.
- A Python environment at `.venv` with pandas, pyarrow, pyyaml, scipy and pytest. scikit-learn is also needed for the risk models.
- `src/simulation/build_traffic.py` sets its `SUMO` path to the macOS EclipseSUMO framework. On another system, change that constant. `run_experiment.py` uses the `sumo` executable on PATH unless you pass `--sumo`.

## Run the pipeline

From the project root:

```bash
.venv/bin/python -m pytest -q
.venv/bin/python src/simulation/driver_parameters.py
.venv/bin/python -m src.simulation.run_experiment --output data/experiments/<new_run_name>
.venv/bin/python src/processing/build_trip_datasets.py --experiment data/experiments/<new_run_name>
.venv/bin/python -m src.validation.validate_outputs data/experiments/<new_run_name>
```

Notes:

- The experiment is one run at low background density. The runner has no run-count option, and it refuses any density other than `low`.
- The runner uses the saved values in `data/population/driver_parameters.csv`. Before the run it checks that file against `drivers_300.csv` and the config, and it stops on any mismatch. If the config changes, run `driver_parameters.py` first.
- The output folder must not exist yet: `run_experiment.py` refuses an existing folder. `driver_parameters.py` and `build_traffic.py` overwrite their outputs, and `build_trip_datasets.py` rewrites its tables inside an existing folder.
- The routes in `routes/low_density/` are already built. Run `src/simulation/build_traffic.py` only to rebuild them, because it overwrites those files.
- The kept run took 288 s on macOS (arm64) and ended at 15,778 s of simulated time. A rerun of the current code on the same machine took 470 s. Its telemetry is about 240 MB.

## Outputs of one run

| Path | Contents |
|---|---|
| `telemetry/run_id=run_0001/part-0000.parquet` | Per-step vehicle state (2,834,301 rows) |
| `trip_summary.parquet` | One row per driver trip (3,000) |
| `driver_parameters.parquet` | Configured parameters per trip, split into demographic and random parts |
| `aggregated/trip_features_run_0001.parquet` | Trip-level features (183 columns) |
| `engineered/trip_features_engineered_run_0001.parquet` | Engineered features (172 columns) |
| `manifest.json`, `raw/run_0001/run.json` | Arguments, input hashes, thresholds, outcome |
| `validation_report.json`, `data_quality.json`, `data_dictionary.json` | Checks and definitions |

## Repository layout

- `config/driver_profiles.yaml`: driver parameters, traffic settings and event thresholds (`driver-mapping-0.3`).
- `data/population/`: `drivers_300.csv` (demographics) and `driver_parameters.csv` (per-driver values).
- `network/`, `routes/low_density/`: mapped network and route inputs.
- `src/population/`: demographic generator.
- `src/simulation/`: driver parameters, traffic builder and simulation runner.
- `src/processing/`: trip-level tables.
- `src/validation/`: output checks.
- `src/risk_models/`, `src/pricing/`: downstream analysis.
- `tests/`: pytest suite.

## Enrichment files (out of date)

`data/research_enrichment_v1/` and [dataset_enrichment.md](docs/dataset_enrichment.md) were built for the earlier 12-run design (`balanced_12`), which has been removed. They have not been rebuilt for `low_density_1run_full` and should not be used with it.
