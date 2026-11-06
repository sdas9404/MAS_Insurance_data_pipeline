"""Build per-trip datasets from one experiment folder of raw SUMO runs.

Input: <experiment>/raw/run_XXXX/ folders written by src.simulation.run_experiment, plus the
experiment's manifest.json (for the event thresholds) and the driver demographics CSV.

For each run this writes two tables with one row per driver trip (3000 per run):
  aggregated/trip_features_run_XXXX.parquet
      every telemetry feature averaged over the trip (_mean, _min, _max, _sample_count), the
      observed fractions (stopped, above limit, short headway, low TTC), event counts and
      durations per trip, the configured driver parameters, and the demographics.
  engineered/trip_features_engineered_run_XXXX.parquet
      the aggregated table plus engineered features; columns with no variation are removed.

The experiment folder also gets data_dictionary.json, which names each column group and the
columns the research student may want to drop (identifiers, demographics, and leakage candidates).

The raw per-step telemetry stays where the simulator wrote it: telemetry/run_id=run_XXXX/part-0000.parquet.
"""
import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[2]
POPULATION = ROOT / 'data/population/drivers_300.csv'
DEMOGRAPHICS = ['age_group', 'gender', 'experience', 'risk_nature']

# Per-step numeric telemetry from the simulator (run_experiment.NUMBERS), excluding time_s, which
# identifies the departure slot and so the driver (see the data dictionary).
TELEMETRY_NUMERIC = ['speed_mps', 'accel_mps2', 'jerk_mps3', 'lane_position_m', 'x_m', 'y_m', 'distance_m',
                     'lane_max_speed_mps', 'speed_to_lane_limit_ratio', 'leader_gap_sumo_m', 'leader_gap_physical_m',
                     'leader_speed_mps', 'time_headway_s', 'longitudinal_ttc_s', 'current_waiting_time_s',
                     'upcoming_tls_distance_m', 'heading_deg', 'time_loss_s', 'allowed_speed_mps']
# Derived per step before aggregation.
DERIVED_NUMERIC = ['abs_jerk_mps3', 'positive_accel_mps2', 'braking_mps2', 'speed_excess_ratio', 'relative_speed_mps']
CATEGORICAL = ['lane_id', 'edge_id', 'leader_id', 'upcoming_tls_state']
MOVING_SPEED_MPS = 2.0  # about 7 km/h; time headway is summarised over samples at or above this speed only
FLAGS = ['is_stopped', 'above_lane_limit', 'short_headway', 'low_ttc']
EVENT_NAMES = {'acceleration': 'event_harsh_acceleration', 'braking': 'event_hard_braking',
               'network_speed_exceedance': 'event_simulator_limit_exceedance', 'short_headway': 'event_short_following_gap',
               'longitudinal_near_miss': 'event_ttc_near_miss', 'lane_change': 'event_lane_change',
               'red_light_violation': 'event_red_signal_entry_observed', 'collision': 'event_sumo_collision_involvement'}
CONFIG_COLUMNS = ['tau', 'sigma', 'speedFactor', 'accel', 'decel', 'minGap', 'actionStepLength', 'emergencyDecel',
                  'startupDelay', 'lcStrategic', 'lcSpeedGain', 'lcCooperative', 'lcKeepRight', 'lcAssertive',
                  'lcOvertakeRight', 'apparentDecel', 'jmDriveAfterRedTime', 'jmIgnoreFoeProb', 'jmIgnoreFoeSpeed',
                  'red_light_violator']
# Trip-summary fields carried through. mean and max speed are dropped (the telemetry aggregate has them).
TRIP_FIELDS = ['run_id', 'vehicle_id', 'driver_id', 'trip_index', 'status', 'completed', 'departed', 'teleported',
               'teleport_count', 'exposed_time_s', 'exposed_km', 'distance_weighted_speed_ratio', 'depart_s', 'arrival_s',
               'duration_s', 'route_distance_m', 'waiting_time_s', 'time_loss_s', 'depart_delay_s', 'median_speed_mps',
               'p95_speed_mps']
KINDS = ['acceleration', 'braking', 'network_speed_exceedance', 'short_headway', 'longitudinal_near_miss',
         'lane_change', 'red_light_violation', 'collision']


def thresholds(experiment):
    args = json.loads((experiment / 'manifest.json').read_text())['arguments']
    # Density label from the background route file the runs used, e.g. background_medium.rou.xml -> medium.
    density = Path(args['background_routes']).stem.split('.')[0].removeprefix('background_')
    return dict(accel=args['acceleration'], braking=args['braking'], ratio=args['network_speed_ratio'],
                headway=args['headway_s'], ttc=args['ttc_s'], step=args['step_length'], density=density)


def demographics():
    with open(POPULATION, newline='', encoding='utf-8') as handle:
        return {row['driver_id']: {k: row[k] for k in DEMOGRAPHICS} for row in csv.DictReader(handle)}


def step_table(path, th):
    """Per-step table with the derived columns and the 0/1 flags, one row per recorded step.

    Time headway is gap / own speed, so it grows without bound as a car slows to a stop (a queued car
    at 0.2 m/s with a 5 m gap has a 25 s headway). Headway is therefore kept only for moving samples
    (speed >= MOVING_SPEED_MPS); stopped and crawling samples get a null headway. The raw telemetry
    file keeps every value.
    """
    t = pq.read_table(path, columns=['vehicle_id'] + TELEMETRY_NUMERIC + CATEGORICAL)
    moving = pc.greater_equal(t['speed_mps'], pa.scalar(MOVING_SPEED_MPS))
    headway = pc.if_else(moving, t['time_headway_s'], pa.scalar(None, pa.float64()))
    t = t.set_column(t.column_names.index('time_headway_s'), 'time_headway_s', headway)
    speed, acc, ratio = t['speed_mps'], t['accel_mps2'], t['speed_to_lane_limit_ratio']
    zero = pa.scalar(0.0, pa.float64())
    derived = {
        'abs_jerk_mps3': pc.abs(t['jerk_mps3']),
        'positive_accel_mps2': pc.if_else(pc.greater(acc, zero), acc, zero),
        'braking_mps2': pc.if_else(pc.less(acc, zero), pc.negate(acc), zero),
        'speed_excess_ratio': pc.if_else(pc.greater(ratio, pa.scalar(1.0)), pc.subtract(ratio, pa.scalar(1.0)), zero),
        'relative_speed_mps': pc.subtract(t['leader_speed_mps'], speed),
    }
    flags = {
        'is_stopped': pc.less(speed, pa.scalar(0.1)),
        'above_lane_limit': pc.greater(ratio, pa.scalar(th['ratio'])),
        'short_headway': pc.less(t['time_headway_s'], pa.scalar(th['headway'])),
        'low_ttc': pc.less(t['longitudinal_ttc_s'], pa.scalar(th['ttc'])),
    }
    for name, values in derived.items():
        t = t.append_column(name, values)
    for name, values in flags.items():
        t = t.append_column(name, pc.cast(values, pa.float64()))
    return t


def aggregate_steps(t):
    """One dict per trip: mean/min/max/sample_count for numeric columns, counts and fractions for flags,
    and counts plus the most common value for categorical columns."""
    numeric = TELEMETRY_NUMERIC + DERIVED_NUMERIC
    aggs = []
    for c in numeric:
        aggs += [(c, 'mean'), (c, 'min'), (c, 'max'), (c, 'count')]
    for c in FLAGS:
        aggs += [(c, 'sum'), (c, 'mean'), (c, 'count')]
    for c in CATEGORICAL:
        aggs += [(c, 'count'), (c, 'count_distinct')]
    g = t.group_by('vehicle_id').aggregate(aggs)
    rows = {r['vehicle_id']: {} for r in g.select(['vehicle_id']).to_pylist()}
    for r in g.to_pylist():
        out = rows[r['vehicle_id']]
        for c in numeric:
            out[f'{c}_mean'] = r[f'{c}_mean']
            out[f'{c}_min'] = r[f'{c}_min']
            out[f'{c}_max'] = r[f'{c}_max']
            out[f'{c}_sample_count'] = r[f'{c}_count']
        for c in FLAGS:
            out[f'{c}_true_samples'] = r[f'{c}_sum']
            out[f'{c}_fraction'] = r[f'{c}_mean']
            out[f'{c}_sample_count'] = r[f'{c}_count']
        for c in CATEGORICAL:
            out[f'{c}_sample_count'] = r[f'{c}_count']
            out[f'{c}_distinct_count'] = r[f'{c}_count_distinct']
    for c in CATEGORICAL:
        if c == 'leader_id':
            continue  # ids of leaders are not a stable feature; the count and distinct count are kept
        counts = defaultdict(Counter)
        for vid, value in zip(t['vehicle_id'].to_pylist(), t[c].to_pylist()):
            if value is not None:
                counts[vid][value] += 1
        for vid, counter in counts.items():
            rows[vid][f'{c}_mode'] = counter.most_common(1)[0][0]
    return rows


def trip_rows(run_dir, experiment, run_id, density):
    summary = pq.read_table(run_dir / 'trip_summary.parquet').to_pylist()
    dem = demographics()
    rows = {}
    for s in summary:
        vid = s['vehicle_id']
        row = {('trip_id' if k == 'vehicle_id' else ('final_status' if k == 'status' else k)): s[k] for k in TRIP_FIELDS}
        row.update(dem[s['driver_id']])
        row.update(source_experiment=experiment.name, density=density, is_background=False)
        for kind in KINDS:
            row[EVENT_NAMES[kind] + '_count'] = s[kind + '_count']
            row[EVENT_NAMES[kind] + '_duration_s'] = s[kind + '_duration_s']
        rows[vid] = row
    return rows


def add_configured(rows, run_dir):
    params = pq.read_table(run_dir / 'driver_parameters.parquet')
    present = [c for c in CONFIG_COLUMNS if c in params.column_names]
    for r in params.select(['vehicle_id'] + present).to_pylist():
        target = rows[r['vehicle_id']]
        for c in present:
            target['configured_' + c] = r[c]


def fill_counts(rows):
    count_suffixes = ('_sample_count', '_true_samples', '_distinct_count', '_count')
    columns = {k for r in rows.values() for k in r}
    for col in columns:
        if col.endswith(count_suffixes) or col.endswith('_duration_s'):
            for r in rows.values():
                if r.get(col) is None:
                    r[col] = 0


def engineer(rows):
    """Engineered features from the aggregated columns of each trip row."""
    for r in rows.values():
        duration = r.get('duration_s')
        route_m = r.get('route_distance_m')
        route_km = route_m / 1000 if route_m else None
        r['avg_speed_route_mps'] = route_m / duration if route_m and duration else None
        r['duration_per_route_km_s'] = duration / route_km if duration and route_km else None
        r['time_loss_ratio'] = r['time_loss_s'] / duration if r.get('time_loss_s') is not None and duration else None
        r['waiting_ratio'] = r['waiting_time_s'] / duration if r.get('waiting_time_s') is not None and duration else None
        events = [v for k, v in r.items() if k.startswith('event_') and k.endswith('_count')]
        r['events_total'] = sum(events)
        r['events_per_route_km'] = sum(events) / route_km if route_km else None
        for name in EVENT_NAMES.values():
            r[name + '_per_route_km'] = r[name + '_count'] / route_km if route_km else None
        smax, smin = r.get('speed_mps_max'), r.get('speed_mps_min')
        r['speed_range_mps'] = smax - smin if smax is not None and smin is not None else None
        pos, brake = r.get('positive_accel_mps2_mean'), r.get('braking_mps2_mean')
        r['accel_asymmetry_mps2'] = pos - brake if pos is not None and brake is not None else None
        ttc = r.get('longitudinal_ttc_s_min')
        r['log_min_ttc'] = math.log(max(ttc, 0.1)) if ttc is not None else None
        n = r.get('speed_mps_sample_count') or 0
        r['leader_presence_fraction'] = r.get('leader_gap_physical_m_sample_count', 0) / n if n else None
    return rows


def arrow_table(rows):
    """Column order from the first row; types from the first non-null value of each column."""
    order = list(rows[next(iter(rows))].keys())
    data = list(rows.values())
    columns = {}
    for name in order:
        values = [r.get(name) for r in data]
        sample = next((v for v in values if v is not None), None)
        if isinstance(sample, bool):
            typ = pa.bool_()
        elif isinstance(sample, int):
            typ = pa.int64()
        elif isinstance(sample, str):
            typ = pa.string()
        else:
            typ = pa.float64()
        columns[name] = pa.array(values, type=typ)
    return pa.table(columns)


def drop_constant(table):
    dropped = []
    keep = []
    for name in table.column_names:
        col = table[name]
        if pa.types.is_integer(col.type) or pa.types.is_floating(col.type) or pa.types.is_boolean(col.type):
            if pc.count_distinct(col).as_py() <= 1:  # counts non-null distinct values only
                dropped.append(name)
                continue
        keep.append(name)
    return table.select(keep), dropped


def build_run(experiment, run_index, th):
    run_id = f'run_{run_index:04d}'
    run_dir = experiment / 'raw' / run_id
    rows = trip_rows(run_dir, experiment, run_id, th['density'])
    steps = step_table(experiment / 'telemetry' / f'run_id={run_id}' / 'part-0000.parquet', th)
    per_trip = aggregate_steps(steps)
    for vid, values in per_trip.items():
        rows[vid].update(values)
    add_configured(rows, run_dir)
    fill_counts(rows)
    rows = {vid: rows[vid] for vid in sorted(rows, key=lambda v: (rows[v]['driver_id'], rows[v]['trip_index']))}
    aggregated = arrow_table(rows)
    engineered_rows = engineer(rows)
    engineered_all = arrow_table(engineered_rows)
    engineered, dropped = drop_constant(engineered_all)
    (experiment / 'aggregated').mkdir(exist_ok=True)
    (experiment / 'engineered').mkdir(exist_ok=True)
    pq.write_table(aggregated, experiment / 'aggregated' / f'trip_features_{run_id}.parquet', compression='zstd')
    pq.write_table(engineered, experiment / 'engineered' / f'trip_features_engineered_{run_id}.parquet', compression='zstd')
    return dict(run_id=run_id, trips=aggregated.num_rows, aggregated_columns=aggregated.num_columns,
                engineered_columns=engineered.num_columns, dropped_constant_columns=dropped)


def column_groups(names):
    """Group each column for the research student. Patterns are matched in this order."""
    groups = {'identifier': [], 'demographic_label': [], 'leakage_candidate': [], 'engineered': [], 'event_count': [],
              'observed_fraction': [], 'trip_outcome': [], 'telemetry_statistic': []}
    leakage_exact = {'depart_s', 'arrival_s', 'depart_delay_s', 'route_distance_m', 'edge_id_mode', 'lane_id_mode'}
    trip_outcome_exact = {'final_status', 'exposed_km', 'exposed_time_s', 'completed', 'departed', 'teleported',
                          'teleport_count', 'distance_weighted_speed_ratio', 'waiting_time_s', 'time_loss_s', 'duration_s',
                          'median_speed_mps', 'p95_speed_mps'}
    for n in names:  # first matching rule wins
        if n in ('run_id', 'trip_id', 'driver_id', 'trip_index', 'source_experiment', 'density', 'is_background'):
            groups['identifier'].append(n)
        elif n in DEMOGRAPHICS:
            groups['demographic_label'].append(n)
        elif n in leakage_exact or n.startswith(('x_m_', 'y_m_', 'configured_')):
            groups['leakage_candidate'].append(n)
        elif n in ENGINEERED_NAMES:
            groups['engineered'].append(n)
        elif n.startswith('event_'):
            groups['event_count'].append(n)
        elif n.endswith(('_fraction', '_true_samples')):
            groups['observed_fraction'].append(n)
        elif n in trip_outcome_exact:
            groups['trip_outcome'].append(n)
        else:
            groups['telemetry_statistic'].append(n)
    return groups


ENGINEERED_NAMES = {'avg_speed_route_mps', 'duration_per_route_km_s', 'time_loss_ratio', 'waiting_ratio', 'events_total',
                    'events_per_route_km', 'speed_range_mps', 'accel_asymmetry_mps2', 'log_min_ttc',
                    'leader_presence_fraction'} | {v + '_per_route_km' for v in EVENT_NAMES.values()}


def write_dictionary(experiment, names, dropped_by_run):
    groups = column_groups(names)
    student_drop = groups['identifier'] + groups['demographic_label'] + groups['leakage_candidate']
    text = {
        'identifier': 'Run, trip, driver and scenario labels. Drop before modelling.',
        'demographic_label': 'age_group, gender, experience (licence stage), risk_nature. Drop, or keep only if the study is about them.',
        'leakage_candidate': 'Trip timing and route identity (depart_s, arrival_s, depart_delay_s, route_distance_m, x_m_*, y_m_*, edge and lane modes) and the per-driver configured parameters. These identify the driver or the route even without the labels. Drop for a behaviour-only model.',
        'trip_outcome': 'Trip status and trip-level measurements from SUMO tripinfo and trip summary.',
        'telemetry_statistic': 'Per-step SUMO telemetry averaged over the trip: _mean, _min, _max, _sample_count.',
        'event_count': 'Counts and durations of detected driving events per trip (event_*_count, event_*_duration_s). Zero if none.',
        'observed_fraction': 'Fraction of sampled steps meeting a condition (_fraction), and the number of such steps (_true_samples).',
        'engineered': 'Features computed from the aggregated columns (rates per route km, time-loss ratio, log TTC, and similar).',
    }
    payload = dict(
        note='Columns per group. student_drop_candidates lists every identifier, demographic and leakage column; drop these for a behaviour-only model.',
        student_drop_candidates=student_drop,
        groups={g: dict(description=text[g], columns=cols) for g, cols in groups.items()},
        dropped_constant_columns_by_run=dropped_by_run,
        definitions={
            'time_headway_s_*': f'gap to leader / own speed, over samples with speed >= {MOVING_SPEED_MPS} m/s only (stopped samples would inflate it)',
            'short_headway_fraction': 'share of moving samples with a leader whose time headway is below the short-headway threshold',
            'final_status': 'completed, incomplete (still driving at the simulation cap) or not_departed_by_cap',
        },
    )
    (experiment / 'data_dictionary.json').write_text(json.dumps(payload, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--experiment', type=Path, required=True, help='experiment folder containing raw/run_XXXX')
    parser.add_argument('--runs', type=int, default=5)
    args = parser.parse_args()
    experiment = args.experiment.resolve()
    th = thresholds(experiment)
    report = [build_run(experiment, i, th) for i in range(1, args.runs + 1)]
    names = pq.read_schema(experiment / 'engineered' / f'trip_features_engineered_run_0001.parquet').names
    write_dictionary(experiment, names, {r['run_id']: r['dropped_constant_columns'] for r in report})
    (experiment / 'build_report.json').write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == '__main__':
    main()
