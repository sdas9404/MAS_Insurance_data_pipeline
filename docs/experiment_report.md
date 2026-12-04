# Experiment report: low-density run

Folder: `data/experiments/low_density_1run_full`. Method: [methodology.md](methodology.md). Interpretation: [data_interpretation.md](data_interpretation.md).

## 1. Run settings

| Setting | Value |
|---|---|
| Runs | 1 (`run_0001`), low background density only |
| Base seed | 1001 |
| Drivers | 300, with 10 trips each (3,000 trips) |
| Scheduled departures | one every 3.6 s over 3 hours (six trips departed late; section 3) |
| Background traffic | 200 vehicles per hour (600 in the run) |
| Step length | 0.5 s |
| Car following and lane changing | Krauss and LC2013 |
| Simulation cap | 28,800 s. The run ended at 15,778 s. |
| Collisions | action `warn`; junction checks on |
| Network speed status | unverified |
| Event thresholds | acceleration ≥ 3.0 m/s²; braking ≤ −4.5 m/s²; speed ratio > 1.05; headway < 1.0 s; closing TTC < 1.5 s; minimum episode 1.0 s |
| SUMO | 1.28.0 |
| Runtime | 288 s (macOS, arm64) |

## 2. Validation

`validate_outputs.py` passed (`validation_report.json`, overall `passed: true`). It checked 3,000 trips, 10 per driver; unique vehicle IDs; telemetry keys unique and joined to trips; consecutive-step jerk recomputed; aggregated rows and sample counts consistent; engineered table finite (0 non-finite values); and driver parameters identical across runs. The test suite in `tests/` was not re-run for this report.

## 3. Trips

| Measure | Value |
|---|---|
| Trips completed | 3,000 of 3,000 |
| Departure delay | Median 0.2 s; 99th percentile 2.6 s. Six trips departed at least 60 s late: five 2.2 to 3.3 h late (7,828 to 11,918 s) and one 38 min late (2,271 s). |
| Teleports, incomplete trips, not departed | 0, 0, 0 |
| Median trip duration | 267.5 s (range 70.0 to 4,807.5 s) |
| Exposed distance (sampled) | 8,354 km (TripInfo route length 8,365 km) |
| Exposed time (sampled) | 393.2 h |
| Telemetry rows | 2,834,301 |
| Background vehicles | 600 departed, 600 arrived |

## 4. Driver parameters

Values across the 300 drivers (`data/population/driver_parameters.csv`):

| Parameter | SUMO default | Min | Mean | Max | Values clipped |
|---|---|---|---|---|---|
| tau (s) | 1.0 | 0.711 | 1.008 | 1.316 | 0 |
| sigma | 0.5 | 0.344 | 0.523 | 0.680 | 0 |
| speedFactor | 1.0 | 0.850 | 1.001 | 1.164 | 5 |
| accel (m/s²) | 2.6 | 1.800 | 2.598 | 3.533 | 2 |

- Mean `accel` by age group: young 2.86, middle 2.60, old 2.42. Young men average 3.01 and old women 2.28.
- 38 drivers have a configured `accel` above 3.0 m/s².
- 11 drivers are configured red-light violators: 3 young, 8 middle, none old.

## 5. Recorded events

Counts are per trip, from `trip_summary.parquet`. "Trips with at least one" is the number of the 3,000 trips with one or more episodes.

| Event | Episodes | Trips with at least one | Definition |
|---|---|---|---|
| Acceleration | 289 | 164 | ≥ 3.0 m/s² for at least 1 s |
| Braking | 11,581 | 2,912 | ≤ −4.5 m/s² for at least 1 s |
| Network speed exceedance | 9,346 | 599 | Speed above 1.05 × SUMO lane limit for at least 1 s (limit unverified) |
| Short headway | 311 | 275 | Time headway below 1.0 s for at least 1 s |
| Closing TTC below 1.5 s | 1,756 | 1,339 | Closing TTC below 1.5 s for at least 1 s; `longitudinal_near_miss` in the data, not a verified near-miss |
| Lane change | 3,199 | 1,514 | Official SUMO lane-change records |
| Red-light crossing | 72 | 67 | Crossing a signal that showed red on the last step the vehicle sampled it |
| Collision | 1 | 1 | One vehicle-pair collision (driver D128, trip 9); two vehicle-steps recorded as colliding |

Notes:

- **Acceleration** episodes came from 32 drivers. All 32 are in the group of 38 configured above 3.0 m/s². Six of those 38 had no episodes.
- **Red-light crossings** came from 52 drivers. Ten of the 11 configured violators crossed (28 crossings). The other 42 drivers, who were not configured as violators, made 44 crossings. The configured setting therefore explains only part of the crossings.
- **Episode files:** the kept run did not keep its per-episode table (`driving_events.parquet`), and the current runner does not write one. These counts come from the trip table.

## 6. Missing values in telemetry

Out of 2,834,301 telemetry rows:

| Field | Null rows | Share | Meaning of null |
|---|---|---|---|
| `leader_id` (and leader gap, leader speed) | 1,003,564 | 35.4% | No usable leader found |
| `time_headway_s` | 1,874,354 | 66.1% | No leader, or ego speed is zero |
| `longitudinal_ttc_s` | 2,411,897 | 85.1% | No leader, or no positive closing speed |
| `upcoming_tls_id` | 296,365 | 10.5% | No signal ahead within the search range |
| `jerk_mps3` | 3,000 | 0.1% | First observation of each trip |

So a usable leader was present in 64.6% of rows, headway was defined in 33.9%, and closing TTC in 14.9%. Use these denominators. A null does not mean safe.

## 7. Limitations

- **One replication.** There is no spread across runs, so every figure describes this one simulated population.
- **One collision in 3,000 trips.** That is too few for any crash model.
- **Late departures.** Five trips entered 2.2 to 3.3 h after schedule, and one entered 38 min late. Their trip durations were normal (158.5 to 381 s), so the delays are not in the duration figures. The earlier run notes attribute the five long delays to a blocked bottleneck stub; the kept files do not show the cause.
- **Queueing.** The longest trip took 80 min (4,807.5 s). The earlier run notes say 14 trips queued at the bottleneck. The kept files do not let that count be checked.
- **Speed limits are unverified.** Exceedance is relative to SUMO lane limits. `network_speed_audit.json` lists 153 tertiary lanes near 80 km/h.
- **`startupDelay`** has no runtime value, because SUMO's getter returns nothing.
- **Red-light crossings** include drivers who were not configured as violators. This report does not separate the causes.
- **Parameter check.** The manifest records that departure-time parameters were compared with SUMO's getters, and the run stops on any mismatch. The per-vehicle comparison records are not kept, so this folder cannot show the check's detail.

## 8. Files in the kept folder

- `telemetry/run_id=run_0001/part-0000.parquet` (about 240 MB)
- `trip_summary.parquet`, `driver_parameters.parquet`, `simulation_runs.parquet`
- `raw/run_0001/`: `run.json`, `command.json`, `collisions.xml`, `trip_summary.parquet`, `driver_parameters.parquet`
- `aggregated/trip_features_run_0001.parquet` and `engineered/trip_features_engineered_run_0001.parquet`
- `manifest.json`, `data_dictionary.json`, `data_quality.json`, `build_report.json`, `validation_report.json`, `network_speed_audit.json`
- `build.log` and `validate.log`
- `risk_models/`: downstream analysis. See [risk_model_report.md](../data/experiments/low_density_1run_full/risk_models/risk_model_report.md).
