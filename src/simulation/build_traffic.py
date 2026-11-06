"""Build the traffic for the driver study on the mapped network.

- Driver trips: 300 drivers x 10 trips = 3000 trips. The k-th trip departs at k * driver_trip_period_s and
  belongs to driver (k mod 300) + 1, as trip (k // 300) + 1. Each trip id is D<nnn>_T<mm>.
- Background traffic: one vehicle every background.period_s seconds, SUMO default car type, written to
  background_<density_level>.rou.xml.

Origins and destinations are random (SUMO randomTrips, seeded) and routed by SUMO. Settings come from the
traffic block of config/driver_profiles.yaml; pass --outdir to keep each traffic design in its own folder.
"""
import argparse
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
SUMO = Path('/Library/Frameworks/EclipseSUMO.framework/Versions/1.28.0/EclipseSUMO')


def random_trips(net, routes, begin, end, period, seed, prefix, min_distance, scratch):
    env = dict(os.environ, SUMO_HOME=str(SUMO/'share/sumo'))
    trips = scratch/f'{prefix}_trips.xml'
    cmd = [sys.executable, str(SUMO/'share/sumo/tools/randomTrips.py'), '-n', str(net), '-o', str(trips), '-r', str(routes),
           '-b', str(begin), '-e', str(end), '-p', str(period), '--min-distance', str(min_distance),
           '--seed', str(seed), '--prefix', prefix, '--validate']
    subprocess.run(cmd, check=True, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return ET.parse(routes).getroot().findall('vehicle')


def write_routes(path, vehicles, comment):
    root = ET.Element('routes')
    root.append(ET.Comment(comment))
    for veh in vehicles:
        root.append(veh)
    path.parent.mkdir(parents=True, exist_ok=True)
    ET.indent(ET.ElementTree(root), space='    ')
    ET.ElementTree(root).write(path, encoding='utf-8', xml_declaration=True)


def build(config_path=ROOT/'config/driver_profiles.yaml', n_drivers=300, outdir=None):
    cfg = yaml.safe_load(Path(config_path).read_text())['traffic']
    if outdir is None:  # one folder per traffic design, so a new design never overwrites an earlier one
        outdir = ROOT/'routes'/f'{cfg["background"]["density_level"]}_density'
    outdir = Path(outdir)
    net = ROOT/cfg['network']
    scratch = outdir/'_scratch'
    scratch.mkdir(parents=True, exist_ok=True)
    horizon = cfg['horizon_s']

    # Driver trips: one route file from randomTrips with every route routed by SUMO.
    driver_period = cfg['driver_trip_period_s']
    expected_trips = n_drivers * cfg['trips_per_driver']
    raw = random_trips(net, scratch/'driver_routes.xml', 0, horizon, driver_period, cfg['seeds']['driver_trips'],
                       'drv', cfg['min_distance_m'], scratch)
    raw = sorted((v for v in raw if float(v.get('depart')) < horizon), key=lambda v: (float(v.get('depart')), v.get('id')))
    if len(raw) != expected_trips:
        raise RuntimeError(f'Expected {expected_trips} driver trips, routed {len(raw)}')
    driver_vehicles = []
    counts = {}
    for k, veh in enumerate(raw):
        driver = k % n_drivers + 1
        trip = k // n_drivers + 1
        veh.set('id', f'D{driver:03d}_T{trip:02d}')
        counts[driver] = counts.get(driver, 0) + 1
        driver_vehicles.append(veh)
    assert set(counts.values()) == {cfg['trips_per_driver']}
    write_routes(outdir/'drivers_3000.rou.xml', driver_vehicles,
                 f'Driver trips: {n_drivers} drivers x {cfg["trips_per_driver"]} trips, seed {cfg["seeds"]["driver_trips"]}')

    # Medium-density background traffic on the same network.
    bg_period = cfg['background']['period_s']
    background = random_trips(net, scratch/'background_routes.xml', 0, horizon, bg_period, cfg['seeds']['background'],
                              'bg', cfg['background']['min_distance_m'], scratch)
    background = sorted((v for v in background if float(v.get('depart')) < horizon), key=lambda v: (float(v.get('depart')), v.get('id')))
    for i, veh in enumerate(background, start=1):
        veh.set('id', f'bg_{i:06d}')
    write_routes(outdir/f'background_{cfg["background"]["density_level"]}.rou.xml', background,
                 f'Background traffic: {cfg["background"]["density_level"]} density, one vehicle per {bg_period} s')

    manifest = dict(driver_trips=len(driver_vehicles), drivers=n_drivers, trips_per_driver=cfg['trips_per_driver'],
                    driver_trip_period_s=driver_period, background_vehicles=len(background),
                    background_vehicles_per_hour=3600/bg_period, background_density_level=cfg['background']['density_level'],
                    horizon_s=horizon, min_distance_m=cfg['min_distance_m'], seeds=cfg['seeds'], network=cfg['network'])
    (outdir/'traffic_manifest.json').write_text(json.dumps(manifest, indent=2))
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=ROOT/'config/driver_profiles.yaml')
    parser.add_argument('--outdir', type=Path, default=None, help='default: routes/<density_level>_density')
    args = parser.parse_args()
    print(json.dumps(build(args.config, outdir=args.outdir), indent=2))


if __name__ == '__main__':
    main()
