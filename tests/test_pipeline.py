import copy
import xml.etree.ElementTree as ET
from pathlib import Path

import pyarrow as pa
import pytest
import yaml

from src.simulation.driver_parameters import TARGET, check_saved, driver_values, load_config, load_drivers, read_saved, write_values
from src.simulation.run_experiment import ROOT, TELEMETRY, Episodes, following, scenario, seed_for


@pytest.fixture
def cfg(): return load_config(ROOT/'config/driver_profiles.yaml', .5)


@pytest.fixture
def drivers(): return load_drivers(ROOT/'data/population/drivers_300.csv')


def test_config_rejects_tau_below_action_step(tmp_path):
    cfg = yaml.safe_load((ROOT/'config/driver_profiles.yaml').read_text())
    cfg['clip']['tau'] = [.25, 1.0]  # the 0.25 lower bound from the original request, below actionStepLength 0.5
    path = tmp_path/'bad.yaml'; path.write_text(yaml.safe_dump(cfg))
    with pytest.raises(ValueError, match='action step'): load_config(path, .5)


def test_config_rejects_wrong_step(cfg):
    with pytest.raises(ValueError): load_config(ROOT/'config/driver_profiles.yaml', .25)


def test_driver_values_are_replication_stable_and_bounded(cfg, drivers):
    first = [driver_values(cfg, d, 1001) for d in drivers]
    again = [driver_values(cfg, d, 1001) for d in drivers]
    assert first == again
    for v in first:
        for k in TARGET:
            lo, hi = cfg['clip'][k]
            assert lo <= v[k] <= hi
        assert v['tau'] >= cfg['fixed_parameters']['actionStepLength']
        assert (v['jmDriveAfterRedTime'] is None) == (not v['red_light_violator'])


def test_demographic_adjustments_move_in_configured_direction(cfg):
    flat = copy.deepcopy(cfg)
    flat['defaults']['individual_sd'] = {k: 0 for k in TARGET}  # isolate the demographic term
    young_m = driver_values(flat, {'driver_id': 'D1', 'age_group': 'young', 'gender': 'M', 'experience': 'G1'}, 1)
    old_f = driver_values(flat, {'driver_id': 'D2', 'age_group': 'old', 'gender': 'F', 'experience': 'G'}, 1)
    assert young_m['speedFactor'] > 1.0 > old_f['speedFactor']
    assert young_m['sigma'] > old_f['sigma']
    assert young_m['accel'] > 2.6 > old_f['accel']


def test_accel_varies_without_changing_other_draws(cfg, drivers):
    values = [driver_values(cfg, d, 1001) for d in drivers]
    accels = [v['accel'] for v in values]
    assert len(set(accels)) > 250 and max(accels) > 3.0  # harsh acceleration (3.0 m/s^2) is reachable
    no_accel = copy.deepcopy(cfg)
    no_accel['defaults']['individual_sd']['accel'] = 0  # accel draws come from their own stream
    for d, v in zip(drivers, values):
        w = driver_values(no_accel, d, 1001)
        assert (w['tau'], w['sigma'], w['speedFactor'], w['red_light_violator']) == (v['tau'], v['sigma'], v['speedFactor'], v['red_light_violator'])


def test_headway_kept_only_while_moving(tmp_path):
    import pyarrow.parquet as pq
    from src.processing.build_trip_datasets import CATEGORICAL, TELEMETRY_NUMERIC, step_table
    rows = [dict({c: None for c in TELEMETRY_NUMERIC + CATEGORICAL}, vehicle_id='D001_T01', speed_mps=s, time_headway_s=h, accel_mps2=0.)
            for s, h in [(0.2, 25.0), (1.0, 5.0), (10.0, 1.2)]]
    pq.write_table(pa.Table.from_pylist(rows), tmp_path/'t.parquet')
    t = step_table(tmp_path/'t.parquet', dict(ratio=1.05, headway=1.0, ttc=1.5))
    assert t['time_headway_s'].to_pylist() == [None, None, 1.2]


def write_driver_routes(path, n_drivers=300, trips=10, route='shared'):
    """Driver trip file in the build_traffic layout: trip k departs at k*1.2 s, driver k % n + 1, trip k // n + 1."""
    root = ET.Element('routes'); ET.SubElement(root, 'vType', id='original'); ET.SubElement(root, 'route', id=route, edges='a b')
    for k in range(n_drivers * trips):
        driver, trip = k % n_drivers + 1, k // n_drivers + 1
        v = ET.SubElement(root, 'vehicle', id=f'D{driver:03d}_T{trip:02d}', depart=str(k * 1.2), route=route, type='original')
        ET.SubElement(v, 'param', key='research', value='preserve')
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(root).write(path)
    return path


def values_for(cfg, drivers):
    return {d['driver_id']: driver_values(cfg, d, 1001) for d in drivers}


def test_scenario_one_vtype_per_driver(cfg, drivers, tmp_path):
    routes = write_driver_routes(tmp_path/'drivers.rou.xml')
    path, rows = scenario(cfg, 1001, values_for(cfg, drivers), tmp_path, drivers, routes)
    generated = ET.parse(path).getroot()
    assert len(rows) == 3000 and len({r['driver_id'] for r in rows}) == 300
    by_id = {r['vehicle_id']: r for r in rows}
    for veh in generated.findall('vehicle'):
        row = by_id[veh.get('id')]
        assert veh.get('type') == 'driver_' + row['driver_id']
        assert float(veh.get('speedFactor')) == row['speedFactor']
    for row in rows:
        assert row['tau'] >= row['actionStepLength']
        assert row['apparentDecel'] == row['decel'] and row['emergencyDecel'] == 9
    for d in drivers:
        assert generated.find("vType[@id='driver_%s']" % d['driver_id']) is not None
    violators = {r['driver_id'] for r in rows if r['red_light_violator']}
    with_attribute = {v.get('id')[len('driver_'):] for v in generated.findall('vType') if v.get('jmDriveAfterRedTime') is not None}
    assert with_attribute == violators


def test_saved_values_match_config_and_population(cfg, drivers, tmp_path):
    path = tmp_path/'driver_parameters.csv'
    assert write_values(path, cfg, drivers, 1001) == 300
    values, demographics = read_saved(path)
    check_saved(cfg, drivers, 1001, values, demographics)  # raises if any value or demographic differs


def test_saved_values_refuse_other_seed_and_edits(cfg, drivers, tmp_path):
    path = tmp_path/'driver_parameters.csv'
    write_values(path, cfg, drivers, 1001)
    values, demographics = read_saved(path)
    with pytest.raises(ValueError, match='Regenerate'):
        check_saved(cfg, drivers, 1002, values, demographics)
    values['D001']['tau'] += 0.01
    with pytest.raises(ValueError, match='D001: tau'):
        check_saved(cfg, drivers, 1001, values, demographics)


def test_individual_variation_and_seeds(cfg, drivers, tmp_path):
    routes = write_driver_routes(tmp_path/'drivers.rou.xml')
    _, rows = scenario(cfg, 1001, values_for(cfg, drivers), tmp_path, drivers, routes)
    values = [r['speedFactor'] for r in rows if r['trip_index'] == 1]  # one value per driver
    lo, hi = cfg['clip']['speedFactor']
    # Repeats are allowed only where clipping pins a driver to a bound.
    assert all(values.count(v) == 1 or v in (lo, hi) for v in values)
    assert seed_for(1001, 'driver', 'D001') != seed_for(1001, 'driver', 'D002')


def test_following():
    assert following(8, 2, 10, 5) == (10, 1, 2)
    assert following(8, 2, 0, 5) == (10, None, None)
    assert following(8, 2, 5, 5) == (10, 2, None)


def test_episodes():
    e = Episodes(1)
    row = dict(run_id='r', vehicle_id='v', driver_id='D001', time_s=.5)
    e.update(row, .5, {'braking': (True, 5)})
    row['time_s'] = 1.; e.update(row, .5, {'braking': (True, 6)})
    row['time_s'] = 1.5; e.update(row, .5, {'braking': (False, 0)})
    row['time_s'] = 2.; e.update(row, .5, {'braking': (True, 7)})
    rows = e.finish()
    assert len(rows) == 1 and rows[0]['duration_s'] == 1 and rows[0]['peak_value'] == 6
    assert rows[0]['driver_id'] == 'D001'


def test_arrow_nulls():
    table = pa.Table.from_pylist([dict(run_id='r', vehicle_id='v', driver_id='D001')], schema=TELEMETRY)
    assert table['longitudinal_ttc_s'].null_count == 1
    assert table.schema.field('lane_index').type == pa.int32()


def test_actual_pilot_outputs_read_back():
    from src.validation.validate_outputs import validate
    folder = ROOT/'data/experiments/pilot_v2_junction_conflict'
    if not (folder/'driver_parameters.parquet').exists(): pytest.skip('Pilot run not present')
    result = validate(folder)
    assert result['assignment_rows'] == 300
    assert result['telemetry_rows'] > 0 and result['jerk_values_checked'] > 0


def test_named_route_and_children(cfg, drivers, tmp_path):
    routes = write_driver_routes(tmp_path/'drivers.rou.xml', route='shared')
    path, rows = scenario(cfg, 1001, values_for(cfg, drivers), tmp_path, drivers, routes)
    generated = ET.parse(path).getroot()
    assert generated.find("route[@id='shared']").get('edges') == 'a b'
    assert all(v.get('route') == 'shared' and v.find('param').get('value') == 'preserve' for v in generated.findall('vehicle'))
    assert all(row['original_type'] == 'original' and row['route_id'] == 'shared' for row in rows)
