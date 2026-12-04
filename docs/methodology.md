# Methodology

This describes the current experiment, `data/experiments/low_density_1run_full`, and the code and configuration that produce it. The earlier 12-run balanced design has been removed. Results are in [experiment_report.md](experiment_report.md). What the data can support is in [data_interpretation.md](data_interpretation.md).

## 1. Purpose

The simulator produces synthetic per-step telemetry for 300 drivers, each making 10 trips on a mapped London network around Western University. The driver settings are exploratory. They are SUMO parameters shifted by demographic group, with directions taken from the literature where a source exists and magnitudes chosen by judgment. Nothing is calibrated to measured driving, crashes or claims.

## 2. Inputs

Hashes are the first 12 characters of the SHA-256 values in `manifest.json` and `raw/run_0001/run.json`.

| Input | Role | SHA-256 |
|---|---|---|
| `network/london_filtered.net.xml` | Mapped road network | 8f3f431eb329 |
| `network/london.poly.xml` | Polygons passed to SUMO | not recorded |
| `routes/low_density/drivers_3000.rou.xml` | Driver trips | c3a73470938c |
| `routes/low_density/background_low.rou.xml` | Background vehicles | 24cdccb48141 |
| `config/driver_profiles.yaml` | Parameters, traffic and thresholds (`driver-mapping-0.3`) | 4ddc57449f88 |
| `data/population/drivers_300.csv` | Driver demographics | d02b378feda0 |
| `data/population/driver_parameters.csv` | Saved SUMO values per driver, read by the runner | c52039546b63 |

The config row is the config the kept run used. Since then the unused `replications` key was removed and a comment was edited, so the current config hashes to a4c1c407824c. The simulation inputs are unchanged. The `driver_parameters.csv` row is the file the runner reads, as checked by a rerun after the change.

## 3. Driver population

`src/population/generate_drivers.py` (seed 1001) writes `data/population/drivers_300.csv` with five columns: `driver_id`, `age_group`, `gender`, `experience` (licence stage) and `risk_nature`.

- Age group: young (16–24), middle (25–64), old (65+).
- Gender: F, M.
- Licence stage: G (full), G1, G2.
- Counts and the MTO 2021 targets are in [population_demographics_review.md](population_demographics_review.md).

Only age group, gender and licence stage enter the simulator. `risk_nature` is in the file, but the parameter code (`src/simulation/driver_parameters.py`) and the risk models do not use it.

## 4. Driver parameters

Four SUMO vehicle-type parameters are set per driver: `tau` (desired time headway), `sigma` (driver imperfection), `speedFactor` (multiplier on the lane speed limit) and `accel` (maximum acceleration). For each driver and parameter:

value = clip(default + age adjustment + gender adjustment + licence adjustment + random term)

| Parameter | SUMO default | Random term (SD) | Clip bounds |
|---|---|---|---|
| tau | 1.0 s | 0.10 s | 0.6 to 1.6 s |
| sigma | 0.5 | 0.05 | 0.2 to 0.8 |
| speedFactor | 1.0 | 0.05 | 0.85 to 1.25 |
| accel | 2.6 m/s² | 0.30 m/s² | 1.8 to 3.6 m/s² |

Additive adjustments, from `config/driver_profiles.yaml`:

| Factor | Level | tau | sigma | speedFactor | accel |
|---|---|---|---|---|---|
| Age | young (16–24) | 0 | +0.05 | +0.04 | +0.20 |
| | middle (25–64) | 0 | 0 | 0 | 0 |
| | old (65+) | 0 | +0.05 | −0.03 | −0.20 |
| Gender | F | +0.02 | −0.02 | −0.03 | −0.10 |
| | M | −0.02 | +0.02 | +0.03 | +0.10 |
| Licence | G | 0 | 0 | 0 | 0 |
| | G1 | 0 | +0.05 | +0.02 | +0.10 |
| | G2 | 0 | +0.03 | +0.02 | +0.05 |

- The random term is a normal draw seeded by the base seed (1001), the word `driver` and the driver ID. The same driver has the same term in every run.
- `accel` uses its own seeded stream, so adding it in version 0.3 left the other values unchanged.
- Red-light violators: each driver is a violator with probability 0.06 (young), 0.03 (middle) or 0.01 (old). Violators get `jmDriveAfterRedTime` = 4.0 s, `jmIgnoreFoeProb` = 0.5 and `jmIgnoreFoeSpeed` = 13.9 m/s (50 km/h). Other drivers keep the SUMO default. These values are judgment.
- Fixed for all drivers: `decel` 4.5 m/s², `apparentDecel` equal to `decel`, `emergencyDecel` 9.0 m/s², `minGap` 2.5 m, `actionStepLength` 0.5 s, `startupDelay` 0, lane-change parameters at 1.0 (`lcOvertakeRight` 0), and `speedDev` 0.

The runner does not recompute these values. It reads `data/population/driver_parameters.csv` and checks it against `data/population/drivers_300.csv` and the config: the same drivers, the same demographics, and every value equal to the config's value to a relative tolerance of 1e-12. Flags are read back as booleans. A mismatch stops the run, so a changed config or seed needs `driver_parameters.py` run first.

Evidence and grades for each adjustment are in [driver_parameter_literature.md](driver_parameter_literature.md). The arithmetic and worked examples are in [driver_parameter_adjustments.md](driver_parameter_adjustments.md).

## 5. Traffic

`src/simulation/build_traffic.py` writes `routes/low_density/drivers_3000.rou.xml` and `background_low.rou.xml`.

- Driver trips: 3,000 trips, 300 drivers × 10 trips. Trip k (0 to 2,999) is scheduled to depart at k × 3.6 s, so all schedules fall within a 3-hour horizon. In this run, six trips departed late; see [experiment_report.md](experiment_report.md), section 3. Trip k belongs to driver (k mod 300) + 1 as that driver's trip (k div 300) + 1. Trip IDs are `D<nnn>_T<mm>`.
- Origins and destinations: random pairs at least 1,000 m apart, routed by SUMO (`randomTrips`, seed 2001).
- Background traffic: one vehicle every 18 s, which is 200 per hour, using SUMO's default car type (seed 2002). This gives 600 background vehicles per run.
- The density label `low` is a judgment, because no density definition exists for this network. The runner accepts only `low` and refuses any other density.
- Simulation cap: 28,800 s (8 h). The run stops once every vehicle has arrived.

## 6. Simulation

`src/simulation/run_experiment.py` runs SUMO 1.28.0.

- Step length 0.5 s, with ballistic integration.
- Krauss car following and LC2013 lane changing. SUMO's own driving and safety logic stays active, because the collection code does not override it.
- Collisions: `collision.action` is `warn`, so colliding vehicles stay on the network. Junction collision checks are on (`collision_check_junctions: true`).
- Seeds: base seed 1001 for the parameters and the run. The SUMO seed is recorded in `raw/run_0001/run.json`.
- After every step, subscriptions collect each vehicle's state, including its internal lane. Each vehicle-step becomes one telemetry row.

## 7. Measurements

Telemetry has one row per vehicle per step (2,834,301 rows in this run). Trip summaries are built from those rows.

Leader, headway and TTC:

- The leader search follows the current best lanes with a 200 m minimum lookahead, and it may return a leader further ahead. Where no leader is found, leader fields are null.
- Physical gap = TraCI leader gap + ego `minGap`.
- Time headway = physical gap ÷ ego speed, when ego speed is positive.
- Longitudinal TTC = physical gap ÷ closing speed, when the closing speed is positive and the gap is non-negative. This is not SUMO's SSM TTC, DRAC or PET. SSM output is not enabled.

Acceleration, jerk and speed:

- Jerk = change in acceleration between consecutive observations ÷ elapsed step. It is null at the first observation of each trip and after gaps.
- Speed ratio = speed ÷ the SUMO lane speed limit. Lane limits come from the SUMO lane API. They are not verified as legal limits.

Events are episodes. A run of consecutive qualifying steps counts as one episode if it lasts at least 1.0 s. The episode starts at the preceding sample boundary.

| Event | Threshold |
|---|---|
| `acceleration` | ≥ 3.0 m/s² |
| `braking` | ≤ −4.5 m/s² |
| `network_speed_exceedance` | speed ratio > 1.05 |
| `short_headway` | time headway < 1.0 s |
| `longitudinal_near_miss` | closing TTC < 1.5 s (historical name) |
| `lane_change` | SUMO lane-change records, with no minimum duration |
| `red_light_violation` | vehicle crosses a signal that showed red on the last step the vehicle sampled it |

Exposure and rates:

- Exposed distance and time count sampled observations only. They exclude the first observation, the final arrival step and teleport gaps. Exposed distance is therefore slightly below the TripInfo route length.
- Rates divide by exposed kilometres or hours. A rate is null when exposure is zero.

Trip summary:

- TripInfo is authoritative for departure, arrival, duration, route length, waiting time and time loss.

Thresholds are recorded in `manifest.json` and can be changed on the command line.

## 8. Processing and outputs

1. `run_experiment.py` writes `telemetry/run_id=run_0001/part-0000.parquet`, `trip_summary.parquet`, `driver_parameters.parquet`, `simulation_runs.parquet`, `data_quality.json`, the per-run folder `raw/run_0001/` and `manifest.json`. Episodes, lane-change and collision records are used in memory to build the trip summary and are not written as separate files. The departure check runs on every trip and stops the run on any mismatch.
2. `src/processing/build_trip_datasets.py --experiment <folder>` processes run_0001 and writes `aggregated/trip_features_run_0001.parquet` (3,000 trips, 183 columns), `engineered/trip_features_engineered_run_0001.parquet` (172 columns after constant columns are dropped), `data_dictionary.json` and `build_report.json`.
3. `src/validation/validate_outputs.py <folder>` writes `validation_report.json`. It checks:
   - 3,000 trips per run, 10 per driver
   - unique vehicle IDs per run
   - telemetry keys unique and joined to trips
   - consecutive-step jerk recomputed
   - aggregated rows and sample counts consistent
   - engineered table finite
   - driver parameters identical across runs

## 9. Reproducibility

`manifest.json` records the arguments, input hashes, population hash, SUMO version, installed schema hash and thresholds. `raw/run_0001/run.json` records seeds, counts, runtime and the configuration hash. Reproducing the run needs the same inputs, configuration, seeds and SUMO 1.28.0. A different SUMO build may not give the same output. The manifest also records the hash of `driver_parameters.csv`.

Checked once on this machine after the runner change: a rerun reproduced `trip_summary.parquet` and `driver_parameters.parquet` exactly, used identical SUMO arguments, and matched the kept telemetry once sorted by time and vehicle. Its row order differs between runs, because the runner iterates over a set of vehicle IDs. The feature tables matched within a relative tolerance of 1e-9, and the small differences come from summing in a different order. The config hash differs from the kept run's (section 2).

## 10. Known gaps

1. **Some raw files are missing from the kept folder.** The kept run wrote `driving_events.parquet` and `observed_parameters.parquet`. They were removed during cleanup, and the current runner no longer writes them. The kept `data_quality.json` still has a `driving_events` table entry. The raw SUMO outputs named in `raw/run_0001/command.json` (`tripinfo.xml`, `lanechanges.xml`, `statistics.xml`, `sumo.log`, `warnings.log`) are also absent, so TripInfo and lane-change records cannot be re-checked from the kept files. The departure check ran in the kept run (the manifest records it), but its per-vehicle records are not kept.
2. **`startupDelay`** is accepted by SUMO, but its runtime getter returns nothing, so its runtime value is unverified.
3. **Speed limits are unverified.** `network_speed_audit.json` lists 153 tertiary lanes near 80 km/h. Speed exceedance is relative to SUMO lane limits, not legal limits.
4. **Red-light crossings are not the same as configured violators.** See [experiment_report.md](experiment_report.md), section 5.
5. **Background density and violator settings are judgment.**
6. **`build_traffic.py` hard-codes the macOS SUMO path.**