# Interpreting the low-density simulation data

## What the dataset is

One SUMO replication (`low_density_1run_full`): 300 synthetic drivers, 10 trips each (3,000 trips), on a mapped London network, with low background traffic and an 8-hour cap. All 3,000 trips completed. Each driver's settings come from demographic group (age, gender, licence stage) plus a random individual term. The directions come from the literature and the magnitudes are judgment. Nothing is fitted to measured driving.

## What the data can support

- Testing the pipeline: measurement, joins, aggregation and validation.
- Comparing candidate indicators (headway, closing TTC, braking, speed ratio) on one shared dataset.
- Describing what the simulator produced under these settings.

## What the data cannot support

- **Crash or claims prediction.** There is one collision in 3,000 trips, and the data contain no claims or crash outcomes.
- **Real-world driver risk.** The settings are not calibrated. Group differences show what the configuration produced.
- **Legal speeding.** Road limits are unverified. "Exceedance" means speed above 1.05 times the SUMO lane limit.
- **Variability between runs.** There is one run, so there is no interval across runs.

## Reading the event counts

- Events are episodes of threshold crossings, not incidents. Braking can be a response to traffic, and lane changes are routine.
- The column `longitudinal_near_miss` is a historical name. It counts episodes of closing TTC below 1.5 s, not verified near-misses.
- A red-light crossing means the vehicle entered a signal that showed red on its last sampled step. In this run 52 drivers crossed at least once, but only 11 were configured violators. Most crossings came from drivers who were not configured as violators, so crossings depend on traffic and car following as well as on the configured setting.
- Acceleration episodes came only from drivers configured above 3.0 m/s² (38 drivers). Six of those 38 had none.

## Reading nulls and zeros

- A null is an undefined or unavailable value, not a zero.
- With no usable leader, leader gap, speed, headway and TTC are all undefined. Headway needs positive ego speed. Closing TTC needs positive closing speed.
- In this run a usable leader was present in 64.6% of steps, headway was defined in 33.9% and closing TTC in 14.9%. A row with no value is not a safe following interval.
- Zero is a valid value for lane index and waiting time. A spreadsheet that hides zeros can make those fields look blank.

## Demographic differences

Group differences come from the configuration. For example, young men have a higher configured `accel` (3.01 m/s² on average, against 2.28 m/s² for older women). These differences show what the simulator was set to produce. They are not evidence about real drivers and should not be used for pricing.

## Collisions and junction checks

This run enables junction collision checks (`collision_check_junctions: true`). It recorded one collision. That count reflects these checks and SUMO's collision records. It is not a count of every possible physical crash, and it is not a crash outcome. More runs would show simulator variability, but they would not add external validation.

## Risk nature

`risk_nature` is stored in the population file. The simulator and the risk models do not use it. It should not be read as a driver behaviour variable in this dataset.

## Status

Validation passed. The test suite was not re-run for these documents.
