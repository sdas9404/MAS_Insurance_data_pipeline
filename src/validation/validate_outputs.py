"""Read-back validation of completed experiment artifacts; no simulation required."""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
import math
import pyarrow.parquet as pq


def validate(folder):
    folder=Path(folder)
    params=pq.read_table(folder/'driver_parameters.parquet').to_pylist()
    trips=pq.read_table(folder/'trip_summary.parquet').to_pylist()
    runs=pq.read_table(folder/'simulation_runs.parquet').to_pylist()
    expected={(p['run_id'],p['vehicle_id']):p for p in params}
    assert len(expected)==len(params)==300*len(runs)
    assert {(t['run_id'],t['vehicle_id']) for t in trips}==set(expected)
    for run in runs:
        group=[p for p in params if p['run_id']==run['run_id']]
        assert len({p['driver_id'] for p in group})==len(group)==300
        assert sum(t['completed'] for t in trips if t['run_id']==run['run_id'])==run['arrived_count']
    if len(runs)>1:
        fixed=defaultdict(set)
        for p in params: fixed[p['driver_id']].add((p['tau'],p['sigma'],p['speedFactor']))
        assert len(fixed)==300 and all(len(v)==1 for v in fixed.values())
    paths=list((folder/'telemetry').rglob('*.parquet'))
    assert len(paths)==len(runs) and len(set(p.resolve() for p in paths))==len(paths)
    count=0; validated_jerks=0; observations=0
    for path in paths:
        seen=set(); previous={}
        for batch in pq.ParquetFile(path).iter_batches(batch_size=10000):
            for row in batch.to_pylist():
                row.setdefault('run_id',path.parent.name.split('=',1)[1])
                key=(row['run_id'],row['vehicle_id'],row['time_s'])
                assert key not in seen; seen.add(key)
                assert (row['run_id'],row['vehicle_id']) in expected
                assert expected[(row['run_id'],row['vehicle_id'])]['driver_id']==row['driver_id']
                prev=previous.get(row['vehicle_id'])
                if row['jerk_mps3'] is not None:
                    assert prev is not None
                    assert math.isclose(row['jerk_mps3'],(row['accel_mps2']-prev['accel_mps2'])/(row['time_s']-prev['time_s']),abs_tol=1e-8)
                    validated_jerks+=1
                previous[row['vehicle_id']]=row
                count+=1
    for path in (folder/'raw').glob('*/observed_parameters.parquet'):
        for row in pq.read_table(path).to_pylist():
            expected_row=expected[(row['run_id'],row['vehicle_id'])]
            for key,value in row.items():
                if key not in ['run_id','vehicle_id'] and value is not None: assert math.isclose(expected_row[key],value,abs_tol=1e-6)
            observations+=1
    result=dict(passed=True,assignment_rows=len(params),trip_rows=len(trips),telemetry_rows=count,jerk_values_checked=validated_jerks,observed_driver_parameters_checked=observations,checks=['unique telemetry composite keys','trip joins','one vehicle per driver per run','driver parameters fixed across runs','runtime parameter comparisons','numerical jerk','unique partition paths'])
    (folder/'readback_validation.json').write_text(json.dumps(result,indent=2))
    return result

def validate_trip_experiment(experiment, trips_per_driver=10, drivers=300):
    """Checks for the per-trip layout: raw/run_XXXX from the simulator, aggregated/ and engineered/ per run."""
    experiment=Path(experiment)
    run_dirs=sorted((experiment/'raw').glob('run_*'))
    assert run_dirs, 'no raw runs found'
    expected_trips=drivers*trips_per_driver
    fixed=defaultdict(set); runs=[]
    for run_dir in run_dirs:
        run_id=run_dir.name
        trips=pq.read_table(run_dir/'trip_summary.parquet').to_pylist()
        params=pq.read_table(run_dir/'driver_parameters.parquet').to_pylist()
        assert len(trips)==expected_trips and len({t['vehicle_id'] for t in trips})==expected_trips, run_id
        per_driver=Counter(t['driver_id'] for t in trips)
        assert len(per_driver)==drivers and set(per_driver.values())=={trips_per_driver}, run_id
        expected={p['vehicle_id']:p for p in params}
        assert set(expected)=={t['vehicle_id'] for t in trips}, run_id
        for p in params: fixed[p['driver_id']].add((p['tau'],p['sigma'],p['speedFactor']))
        seen=set(); previous={}; steps=0; jerks=0; event_count=Counter(); per_kind=Counter()
        for batch in pq.ParquetFile(experiment/'telemetry'/f'run_id={run_id}'/'part-0000.parquet').iter_batches(batch_size=50000):
            for row in batch.to_pylist():
                key=(row['vehicle_id'],row['time_s']); assert key not in seen, key; seen.add(key)
                assert row['vehicle_id'] in expected and expected[row['vehicle_id']]['driver_id']==row['driver_id']
                prev=previous.get(row['vehicle_id'])
                if row['jerk_mps3'] is not None:
                    assert prev is not None
                    assert math.isclose(row['jerk_mps3'],(row['accel_mps2']-prev['accel_mps2'])/(row['time_s']-prev['time_s']),abs_tol=1e-8)
                    jerks+=1
                previous[row['vehicle_id']]=row; steps+=1
        for row in pq.read_table(run_dir/'observed_parameters.parquet').to_pylist():
            for key,value in row.items():
                if key not in ('run_id','vehicle_id') and value is not None:
                    assert math.isclose(expected[row['vehicle_id']][key],value,abs_tol=1e-6), (row['vehicle_id'],key)
        for e in pq.read_table(run_dir/'driving_events.parquet').to_pylist(): event_count[e['event_type']]+=1
        for t in trips:
            for kind in ('acceleration','braking','network_speed_exceedance','short_headway','longitudinal_near_miss','lane_change','red_light_violation','collision'):
                per_kind[kind]+=t[kind+'_count']
        assert event_count==per_kind, (run_id, event_count, per_kind)
        agg=pq.read_table(experiment/'aggregated'/f'trip_features_{run_id}.parquet').to_pylist()
        assert len(agg)==expected_trips and len({r['trip_id'] for r in agg})==expected_trips, run_id
        assert sum(r['speed_mps_sample_count'] for r in agg)==steps, run_id
        departed=[r for r in agg if r['departed']]
        assert all(r['speed_mps_sample_count']>0 for r in departed) and all(r['speed_mps_sample_count']==0 for r in agg if not r['departed'])
        eng=pq.read_table(experiment/'engineered'/f'trip_features_engineered_{run_id}.parquet')
        assert eng.num_rows==expected_trips, run_id
        nonfinite=0
        for name,typ in zip(eng.column_names,eng.schema.types):
            if str(typ) in ('double','float'):
                nonfinite+=sum(1 for v in eng[name].to_pylist() if v is not None and not math.isfinite(v))
        assert nonfinite==0, run_id
        runs.append(dict(run_id=run_id,trip_rows=len(trips),telemetry_steps=steps,jerk_values_checked=jerks,events=sum(event_count.values()),aggregated_rows=len(agg),engineered_rows=eng.num_rows,engineered_columns=eng.num_columns,nonfinite_values=nonfinite))
    if len(run_dirs)>1: assert len(fixed)==drivers and all(len(v)==1 for v in fixed.values()), 'parameters differ across runs'
    result=dict(passed=True,runs=runs,drivers=len(fixed),checks=['3000 trips per run, 10 per driver','unique vehicle ids per run','telemetry keys unique and joined to trips','consecutive-step jerk recomputed','observed parameters equal expected','event counts equal trip summary counts','aggregated rows and sample counts consistent','engineered table finite','driver parameters identical across runs'])
    (experiment/'validation_report.json').write_text(json.dumps(result,indent=2))
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('folder'); args=p.parse_args()
    if (Path(args.folder)/'aggregated').exists(): print(json.dumps(validate_trip_experiment(args.folder),indent=2))
    else: print(json.dumps(validate(args.folder),indent=2))
