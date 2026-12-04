# Driver parameter weights: literature and decisions (driver-mapping-0.3)

Status: exploratory SUMO settings. Directions come from the sources below where a source exists. Magnitudes are judgment, not measured values. Nothing here is calibrated to Ontario crash or insurance data.

Config: `config/driver_profiles.yaml`. Generated values: `data/population/driver_parameters.csv`.

## 1. What each driver gets

Each of the 300 drivers in `data/population/drivers_300.csv` gets one vType, `driver_<id>`, with no age, gender or licence label in the id.

- `tau`, `sigma`, `speedFactor`, `accel` = SUMO default + additive adjustments for age band, gender and licence stage + a seeded individual term (depends on base seed and driver id only, so values are the same in every replication) + clipping to bounds.
- Violators only (red-light, junction conflict): `jmDriveAfterRedTime`, `jmIgnoreFoeProb`, `jmIgnoreFoeSpeed`.
- `accel` was fixed at 2.6 m/s² for every driver in version 0.2. From 0.3 it varies by driver, so harsh acceleration can occur. Non-target parameters are fixed at SUMO 1.28 defaults (`fixed_parameters` in the config). The earlier 12-profile ranges are removed.

## 2. SUMO 1.28 semantics

From the SUMO vehicle-type documentation (`sumo.dlr.de/docs/Definition_of_Vehicles,_Vehicle_Types,_and_Routes.html`):

| Parameter | Meaning | SUMO default |
|---|---|---|
| `tau` | Driver's desired (minimum) time headway; "exact interpretation varies by model" | 1.0 s |
| `sigma` | Driver imperfection, 0 = perfect driving, range [0,1] | 0.5 |
| `speedFactor` | Multiplier applied to lane speed limit; per-vehicle, distribution norm(1, 0.1) by default | 1.0 |
| `jmDriveAfterRedTime` | Vehicle violates red if the light changed to red more recently than this many seconds | -1 |
| `jmIgnoreFoeSpeed` | Only foes at or below this speed may be ignored | 0 (only stopped foes) |
| `collision.check-junctions` | Junction collision checks (command-line option) | off |

Consequences:
- **tau is headway, not reaction time.** Reaction-time evidence does not map to tau. A larger tau means larger gaps, which is safer.
- **Reaction time, if modelled, maps to `actionStepLength`**, not tau. This is not implemented (see section 6).
- **`tau` must be ≥ `actionStepLength`** (0.5 s). The project rule rules out the 0.25 s default in the original request.

## 3. Adjustments and the evidence behind them

Grades: **V** = verified metadata (PubMed or Crossref) and abstract read. **S** = search-snippet only, not verified. **J** = judgment, no source gives a magnitude.

| Factor | Parameter | Adjustment | Basis | Source | Grade |
|---|---|---|---|---|---|
| Age 65+ | sigma | +0.05 | Driving-performance variability rises steadily from age 20 to 80 | Svetina 2016 [V] | V (direction), J (magnitude) |
| Age 65+ | speedFactor | −0.03 | Older drivers reduce speed in hard conditions; speed-limit compliance somewhat better | Search snippets (Omaha cohort, simulator work) [S] | S (direction), J (magnitude) |
| Age 16–24 | sigma | +0.05 | Young and novice drivers have far higher crash rates than 35–55 | Simons-Morton 2020 [V]; SHRP 2 IRR 4.00 for 16–17s vs 35–55 | V (risk), J (sigma mechanism) |
| Age 16–24 | speedFactor | +0.04 | Male speeding falls with age | NHTSA FARS 2024, via snippet [S]; Palamara & Stevenson 2003 [S] | S (direction), J (magnitude) |
| Male | speedFactor | +0.03 | Males more likely to offend for speeding | Palamara & Stevenson 2003 [S]; FARS 2024 male 39% vs female 20% (ages 15–20) [S] | S (direction), J (magnitude) |
| Female | speedFactor | −0.03 | Mirror of male | as above | S, J |
| Male | sigma | +0.02 | Young men less stable in headway | Southampton test-driver study [S] | S, J |
| Female | sigma | −0.02 | Mirror of male | as above | S, J |
| Male | tau | −0.02 | Men followed closer (n = 30) | Southampton [S]; **opposed** by Swedish field study (no difference) and Qatar simulator (women shorter spacing) [S] | S, conflicting, small |
| Female | tau | +0.02 | Mirror of male | as above | S, conflicting, small |
| G1 (first stage) | sigma | +0.05 | Novice crash risk and slow, variable hazard response | Simons-Morton 2020 [V]; Sun & Hua 2019 [V] | V (risk), J (sigma mechanism) |
| G1 | speedFactor | +0.02 | Novice speeding is a common concern | Palamara & Stevenson 2003 [S]; Ontario G1/G2 survey, n = 39 [S] | S, J |
| G2 (second stage) | sigma | +0.03 | As G1, smaller | as G1 | J |
| G2 | speedFactor | +0.02 | Speeding offences peaked around 24 months after licensing [S] | Palamara & Stevenson 2003 [S] | S, J |
| Age 16–24 | accel | +0.20 m/s² | Elevated g-force events (harsh acceleration and braking) are more frequent in young and novice drivers | Config cites Simons-Morton et al., naturalistic teen driving studies (`accel_gforce`). Not verified, and not the 2020 paper above [S] | S (direction), J (magnitude) |
| Age 65+ | accel | −0.20 m/s² | Older drivers accelerate more gently | As above [S] | S (direction), J (magnitude) |
| Male | accel | +0.10 m/s² | No source is recorded in the config for a sex difference in acceleration | None | J |
| Female | accel | −0.10 m/s² | Mirror of male | None | J |
| G1 | accel | +0.10 m/s² | Elevated g-force events fall with experience | As above [S] | S (direction), J (magnitude) |
| G2 | accel | +0.05 m/s² | As G1, smaller | As above [S] | S (direction), J (magnitude) |

Reference values with no adjustment: age 25–64, licence G (full), and all tau adjustments for age and licence.

## 4. Where the evidence did not support a change

- **Reaction time by age.** Svetina (2016, n = 351, ages 20–80, verified) shows reaction time rising steadily with age. That is a reaction-time effect, so it is not put on tau. The SUMO parameter for it is `actionStepLength`, which is not in the request. Offered as an option.
- **Headway by age and licence stage.** No verified source found for either. Both adjustments are set to 0.
- **Headway by sex.** Evidence is mixed: Southampton (men closer), Swedish field study (no difference), Qatar simulator (women closer when tailgating). Kept at ±0.02.
- **Novice hazard response.** Sun & Hua (2019, PLoS ONE, verified; 40 novice and 35 experienced drivers) found experienced drivers responded faster to overt and covert hazards. Not mapped to tau. It is the natural basis for an `actionStepLength` option.
- **Speeding by licence stage (G1 vs G2).** No study comparing Ontario G1 and G2 drivers on speeding was found. The Ontario survey has n = 39. The G1/G2 speed adjustments are small and judgment-based.
- **Sex and crash rates.** Simons-Morton (2020) found no male–female difference in crash rates among 16–17-year-olds. This argues against a large sex effect on crashes.

## 5. Red-light running

- **Age.** Younger drivers are more likely to run red lights: a Sacramento camera analysis (under 30s), and a US telephone survey of 880 licensed drivers where age was the only predictor of self-reported red-light running [S].
- **Sex.** No consistent evidence found. The only sex finding is from a student report, which was not used. Sex has no red-light adjustment.
- **Observed rates.** Observed red-light running is described as a few per 1,000 vehicles [S]. The violator shares used here (young 6%, middle 3%, old 1% of drivers) are well above that. They were chosen to produce measurable events in a 300-driver run. This is the largest judgment in the design.
- **Mechanism.** `jmDriveAfterRedTime = 4 s`: a violator reaching a signal less than 4 s after it turned red drives through. Not calibrated.

## 6. Junction conflict and crashes

- Red-light crossings alone produced **no collisions**. In a one-hour, one-replication pilot, 6 crossings and 0 collisions, with or without junction conflict.
- Junction conflict for violators (`jmIgnoreFoeProb = 0.5`, `jmIgnoreFoeSpeed = 13.9` m/s, i.e. 50 km/h) was added to create conflicts. In the same pilot it did not produce collisions.
- Collision logging is set to `collision.action = warn` with `collision.check-junctions = true`, so crashes stay on the network and are recorded in `collisions.xml`. Attribute names were checked against SUMO's collision schema (`time`, `type`, `lane`, `collider`, `victim`, `colliderSpeed`, `victimSpeed`).
- See section 8 for the 12-replication result.

## 7. Changes from the example values in the request

| Request | Used | Reason |
|---|---|---|
| Default tau 0.25 | 1.0 (SUMO default) | 0.25 is below `actionStepLength` 0.5 s, which the project rule forbids. Human headways are also typically well above 0.25 s. |
| Old tau −0.12 to −0.23 | 0 | Shorter headway for older drivers is not supported. The reaction-time evidence points the other way, but reaction time is not tau. |
| Female tau −0.05 to −0.04 | +0.02 | Direction conflicts with the only sign-bearing source (Southampton). Magnitude kept small. |
| Male tau +0.07 to +0.09 | −0.02 | Same. The Southampton direction (men closer) is the only sourced sign, and it is weak. |
| G2 tau +0.32 to +0.40 | 0 | No source for a 0.3 s headway change. Adds a large, unsupported effect. |

The request says "change as you think fit". These changes are the ones I made, and the user should confirm or reverse each one.

## 8. Pilot results

Superseded runs (the one-hour pilots, `pilot_v2_12runs`, `medium_density_5runs`, `low_density_1run`) and the medium-density routes were moved on 2026-12-03 to `~/.Trash/MAS_pipeline_superseded_20261203_1851` (restorable from the Trash). Only `data/experiments/low_density_1run_full` is kept in the repository for risk modelling.

- One replication, one hour, no junction conflict: 300/300 trips completed, 0 teleports, 0 collisions, 6 red-light crossings, 142 near-miss episodes across 108 drivers, 14 short-headway episodes.
- One replication, one hour, with junction conflict: 300/300 completed, 0 collisions, 6 red-light crossings, 143 near-miss episodes, 19 short-headway episodes.
- 12 replications (`pilot_v2_12runs`): not used. That pilot ran with `SUMO_HOME` pointing at the framework root (see its manifest), so SUMO could not read its local XSD schemas; run 6 aborted on a network schema lookup. The cause is fixed in `run_experiment.py`. The pilot should not be cited.
- Medium density, 5 replications (`medium_density_5runs`, config 0.2 saved there as `config_used.yaml`): 3,000 driver trips in 1 hour plus 600 background vehicles on a network of about 119 lane-km. Up to 907 driver vehicles at once; 70% of driver time stopped; per run about 2,660–2,700 trips completed, 290–340 still driving at the 2-hour cap, 11–21 never departed, 67–81 teleported. Harsh acceleration was always 0 (accel fixed at 2.6 m/s²). Too congested for driver differences to show.
- Low density, 1 replication, 4-hour cap (`low_density_1run`, config 0.3): 3,000 driver trips over 3 hours plus 200 background vehicles per hour, 4-hour cap, per-driver accel. 2,981 trips completed, 14 still driving at the cap, 5 never departed, 0 teleports, 1 collision, 71 red-light crossings, 289 harsh-acceleration events. Median share of a trip spent stopped 21% (was 31%). Runtime 5 minutes.
- Low density with an 8-hour cap (`data/experiments/low_density_1run_full`, same config except `max_time_s` 28800): **all 3,000 driver trips and all 600 background vehicles completed**; the run ended by itself at 15,778 s (4.4 h). 0 teleports, 1 collision, 289 harsh-acceleration events. Identical to the 4-hour run up to 14,400 s, because inputs and seeds are the same. **This is the run to use.** Caveats: the 5 trips that could not be inserted onto the bottleneck stub entered only after delays of 2.2–3.3 hours (`depart_delay_s`), then drove normally; the 14 trips caught in the bottleneck queue completed but took up to 80 minutes, mostly queueing.
- The 19 unfinished trips in the 4-hour low-density run are caused by one spot in the network: single-lane road `142399223#0` (649 m) ends at a signal followed by a 7 m stub (`-142216968#0`) and a second junction whose exits must yield to five approaches. Queues on the stub back up the whole road. It is likely an OpenStreetMap conversion artefact (two junctions that should be one). It also causes the slow tail: all 195 completed trips longer than 20 minutes pass through it.

## 9. Limitations

- The `tau` distribution is mostly set by noise, because the demographic tau adjustments are small (±0.02). The headway measure in `run_experiment.py` is (gap + minGap)/speed, so headways are not exactly `tau`. The 1.0 s headway threshold fires rarely (19 episodes in an hour). Near-miss counts (TTC < 1.5 s) are the more active measure. Thresholds are not changed.
- Speeding is measured against the network lane speed, and the network speed limits are unverified (`network_speed_status: unverified`).
- Each driver now makes 10 trips (3,000 per run), with random origins and destinations at least 1 km apart (`src/simulation/build_traffic.py`). Background density levels (medium 600/h, low 200/h) are judgment; no density definition exists for this network.
- Hard braking (deceleration of 4.5 m/s² or more) occurs in almost every trip, because 4.5 is also every driver's configured decel. It separates drivers poorly as a raw count.
- Collisions are rare at low density (1 in 3,000 trips). Too few to use as a classification target.
- The handoff packager (`src/processing/package_handoff.py`) described the earlier 12-persona design. It has been removed, along with its tests.

## 10. Sources

Verified (V) — metadata checked on PubMed or Crossref; abstract read:
- Svetina M (2016). The reaction times of drivers aged 20 to 80 during a divided attention driving. *Traffic Injury Prevention* 17: 810–814. https://doi.org/10.1080/15389588.2016.1157590 (PMID 26980290)
- Simons-Morton BG, Gershon P, O'Brien F, Gensler G (2020). Crash rates over time among younger and older drivers in the SHRP 2 naturalistic driving study. *Journal of Safety Research* 73: 245–251. https://doi.org/10.1016/j.jsr.2020.03.001 (PMID 32563399)
- Sun & Hua (2019). Effects of hazard types on drivers' risk rating and hazard response in a video-based hazard perception task. *PLoS ONE* 14(3): e0214226. https://doi.org/10.1371/journal.pone.0214226 (PMID 30897146)
- Vardaki S, Yannis G (2013). Investigating the self-reported behavior of drivers and their attitudes to traffic violations. *Journal of Safety Research* 46: 1–11. https://doi.org/10.1016/j.jsr.2013.03.001 (PMID 23932680). Qualitative age and gender differences only; no coefficients used.

Search-snippet only (S) — not verified; to be checked before citing in a write-up:
- Palamara P, Stevenson M (2003). Longitudinal investigation of psychosocial risk factors for speeding offences among young motor car drivers. UWA Injury Research Centre, RR 128 (Western Australian Young Driver Cohort). Available via AIC: https://www.aic.gov.au/crg/reports/crg-1301-02
- NHTSA, Fatality Analysis Reporting System 2024 (speeding by sex and age, ages 15–20: males 39%, females 20%).
- University of Southampton eprint 466259 (male test drivers followed at smaller headways; n = 30): https://eprints.soton.ac.uk/466259/
- SWOV, Swedish urban field study on male and female driving (no time-headway difference on most roads).
- Qatar University driving-simulator study on tailgating (women maintained shorter spacing).
- Ontario novice driver survey, n = 39, PMC-hosted (speeding frequency by self-report).
- NHTSA 2002 national survey, 4,010 drivers (speeding self-report highest under age 30).
- US telephone survey, N = 880 licensed drivers (age the only predictor of self-reported red-light running).
- Review of red-light running (observed rates a few per 1,000 vehicles).
- SUMO documentation, vehicle types and junction model: https://sumo.dlr.de/docs/Definition_of_Vehicles,_Vehicle_Types,_and_Routes.html
