# Tau, sigma, speedFactor and accel adjustments by driver

This note explains how each of the 300 drivers gets its tau, sigma, speedFactor and accel. accel was added in driver-mapping-0.3 (section 3a). The values are set in [config/driver_profiles.yaml](../config/driver_profiles.yaml) and calculated in [src/simulation/driver_parameters.py](../src/simulation/driver_parameters.py). The literature behind the adjustments is in [driver_parameter_literature.md](driver_parameter_literature.md).

## 1. The calculation

For each driver and each parameter:

value = clip( default + age adjustment + gender adjustment + licence adjustment + random term )

- **default**: the SUMO 1.28 default for that parameter.
- **age, gender, licence adjustments**: fixed values from the table in section 3, looked up from the driver's row in [data/population/drivers_300.csv](../data/population/drivers_300.csv).
- **random term**: a small seeded value unique to each driver (section 5).
- **clip**: the value is kept inside fixed bounds (section 2).

Each driver's tau, sigma, speedFactor and accel are then fixed for every replication.

## 2. Defaults, random spread and bounds

| Parameter | SUMO default | Random term, 1 sd | Clip bounds | Meaning |
|---|---|---|---|---|
| tau | 1.0 s | 0.10 s | 0.6 to 1.6 s | Desired minimum time headway. Must be at least the 0.5 s action step. |
| sigma | 0.5 | 0.05 | 0.2 to 0.8 | Driver imperfection. 0 is perfect driving. |
| speedFactor | 1.0 | 0.05 | 0.85 to 1.25 | Multiplier on the lane speed limit. Above 1.0 means speeding. |
| accel | 2.6 m/s² | 0.30 | 1.8 to 3.6 m/s² | Maximum acceleration. Harsh acceleration starts at 3.0 m/s². Added in 0.3. |

## 3. Adjustment table

A blank factor means that level changes nothing for that parameter (the value is 0).

| Factor | Level | tau | sigma | speedFactor |
|---|---|---|---|---|
| Age band | young (16–24) | 0 | +0.05 | +0.04 |
| | middle (25–64) | 0 | 0 | 0 |
| | old (65+) | 0 | +0.05 | −0.03 |
| Gender | F | +0.02 | −0.02 | −0.03 |
| | M | −0.02 | +0.02 | +0.03 |
| Licence stage | G (full) | 0 | 0 | 0 |
| | G1 | 0 | +0.05 | +0.02 |
| | G2 | 0 | +0.03 | +0.02 |

Which factors touch which parameter:

- **tau**: gender only. Age and licence stage are zero for tau.
- **sigma**: all three factors. The middle age band and full licence (G) are zero.
- **speedFactor**: all three factors. The middle age band and full licence (G) are zero.

### 3a. accel (added in driver-mapping-0.3)

In 0.2 every driver had accel = 2.6 m/s² (the SUMO default). The harsh-acceleration event fires at 3.0 m/s², so it could never occur. From 0.3, accel is set per driver the same way as the other three:

accel = clip( 2.6 + age + gender + licence + random term ), random term sd 0.30, bounds 1.8 to 3.6 m/s².

| Factor | Level | accel (m/s²) |
|---|---|---|
| Age band | young / middle / old | +0.20 / 0 / −0.20 |
| Gender | F / M | −0.10 / +0.10 |
| Licence stage | G / G1 / G2 | 0 / +0.10 / +0.05 |

- The accel random term is drawn from its own seeded stream, so adding accel did not change any driver's tau, sigma, speedFactor or red-light violator status (checked for all 300 drivers, and covered by a test).
- Result: accel ranges from 1.80 to 3.53 m/s². 38 drivers have accel above 3.0; young men average 3.01, older women 2.28.
- In the low-density run (`data/experiments/low_density_1run_full`), harsh-acceleration events came only from those 38 drivers (7.6 events per driver on average; none for the other 262). The event is therefore close to a marker of configured accel above 3.0.
- Directions follow studies of elevated g-force events (more common in young and novice drivers, falling with experience) and gentler acceleration by older drivers. These sources are search-snippet grade, not verified. Magnitudes are judgment.

## 4. Why some entries are zero

Zero is an empty adjustment, not a missing one. The reasons:

- **tau, age and licence**: no verified source shows that headway changes with age or licence stage. Reaction-time evidence (Svetina 2016) does not carry over to tau, because tau is a headway, not a reaction time. See [driver_parameter_literature.md](driver_parameter_literature.md), section 4.
- **Middle age band (25–64)**: the reference group. Its sigma and speedFactor adjustments are zero.
- **Full licence (G)**: the reference group. Its sigma and speedFactor adjustments are zero.

Because of these zeros, a driver in the middle age band with a full licence is only changed by gender. A driver in the young or old band, or with a G1 or G2 licence, gets more terms.

## 5. The random term

- Each driver gets one random draw per parameter, from a normal distribution with the sd in section 2.
- The draws are seeded from the base seed and the driver ID only. The same driver gets the same random term in every replication.
- The random term is what makes drivers in the same demographic group differ from each other. If it is removed, every driver in a group has the same value.
- The CSV shows it in its own column, so it can be separated from the demographic part.

## 6. Clipping

If the sum is outside the bounds, it is set to the nearest bound. Clipping applies to only a few drivers. In the current file, 7 of the 1,200 values (300 drivers × 4 parameters) are clipped: 5 speedFactor and 2 accel. The clipped flag is stored in the CSV.

## 7. Worked examples

These values are from [data/population/driver_parameters.csv](../data/population/driver_parameters.csv). "Adj" is the sum of the age, gender and licence terms. "Random" is the random term.

| Driver | Group | tau (adj, random) | sigma (adj, random) | speedFactor (adj, random) |
|---|---|---|---|---|
| D001 | middle, F, G | 1.0 + 0.020 − 0.207 = **0.813** | 0.5 − 0.020 − 0.012 = **0.468** | 1.0 − 0.030 − 0.080 = **0.890** |
| D010 | old, M, G | 1.0 − 0.020 − 0.001 = **0.979** | 0.5 + 0.070 + 0.013 = **0.583** | 1.0 + 0.000 + 0.090 = **1.090** |
| D013 | young, F, G2 | 1.0 + 0.020 + 0.017 = **1.037** | 0.5 + 0.060 + 0.024 = **0.584** | 1.0 + 0.030 − 0.039 = **0.991** |
| D094 | young, M, G1 | 1.0 − 0.020 + 0.075 = **1.055** | 0.5 + 0.120 − 0.018 = **0.602** | 1.0 + 0.090 + 0.015 = **1.105** |
| D145 | middle, M, G2 | 1.0 − 0.020 + 0.012 = **0.992** | 0.5 + 0.050 + 0.042 = **0.592** | 1.0 + 0.050 + 0.041 = **1.091** |

For sigma, the number of nonzero terms depends on the group. D001 has one (gender). D010 has two (age and gender). D094 has three (age, gender and licence).

## 8. Where the adjustments come from

Full details and grades are in [driver_parameter_literature.md](driver_parameter_literature.md).

- **sigma, old**: driving-performance variability rises with age (Svetina 2016, verified).
- **sigma, young and G1**: crash rates are much higher for young and novice drivers (Simons-Morton 2020, verified). The mechanism linking this to sigma is a judgment.
- **speedFactor, male and young**: male and young drivers speed more (Palamara & Stevenson 2003, NHTSA FARS 2024; search snippets, not verified).
- **tau, gender**: men followed closer in one small study. Other studies disagree, so this is a small effect.
- **accel, young, old, sex and licence stage**: the direction comes from studies of elevated g-force events, which are more frequent in young and novice drivers and fall with experience, and from gentler acceleration by older drivers. The only source is the `accel_gforce` search snippet, graded S in [driver_parameter_literature.md](driver_parameter_literature.md), section 3. No source was found for a sex difference in acceleration, so the male and female values are judgment. See section 3a.
- **Magnitudes**: all numbers other than the sourced directions above are judgment, not calibration.

## 9. How to change an adjustment

1. Edit the `adjustments` block in [config/driver_profiles.yaml](../config/driver_profiles.yaml).
2. Regenerate the per-driver values: `.venv/bin/python src/simulation/driver_parameters.py`.
3. Rerun the simulation. The config hash changes, so earlier runs no longer match the config.
