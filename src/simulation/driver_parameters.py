"""Per-driver SUMO parameters from the demographic mapping in config/driver_profiles.yaml.

tau, sigma, speedFactor and accel = SUMO default + additive adjustments for age band, gender and
licence stage + a seeded individual term. The individual term is seeded by (base_seed, 'driver',
driver_id) only, so each driver keeps the same values in every replication.
Run as a script to write data/population/driver_parameters.csv.
"""
import argparse
import csv
import hashlib
import math
import random
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
TARGET = ('tau', 'sigma', 'speedFactor', 'accel')
# accel was added in driver-mapping-0.3. Its individual term comes from its own seeded stream, so adding it
# does not change the tau, sigma, speedFactor or red-light violator values drawn for any driver.
OWN_STREAM = ('accel',)
LEVELS = {'age': {'young', 'middle', 'old'}, 'gender': {'F', 'M'}, 'licence': {'G', 'G1', 'G2'}}
FIELD_OF = {'age': 'age_group', 'gender': 'gender', 'licence': 'experience'}


def seed_for(seed, *parts):
    return int.from_bytes(hashlib.sha256((':'.join(map(str, (seed,) + parts))).encode()).digest()[:4], 'big') % 2147483647


def load_config(path, step):
    cfg = yaml.safe_load(Path(path).read_text())
    sim = cfg['simulation']
    if sim['car_follow_model'] != 'Krauss' or sim['lane_change_model'] != 'LC2013':
        raise ValueError('Expected Krauss car-following and LC2013 lane changes')
    if step <= 0 or abs(step - sim['step_length_s']) > 1e-9:
        raise ValueError('step must equal simulation.step_length_s in the config')
    for key in TARGET:
        lo, hi = cfg['clip'][key]
        if not (math.isfinite(lo) and math.isfinite(hi)) or lo > hi or lo <= 0:
            raise ValueError(f'bad clip for {key}')
    if cfg['clip']['sigma'][1] > 1:
        raise ValueError('sigma upper bound above 1')
    floor = math.ceil(cfg['fixed_parameters']['actionStepLength'] / step - 1e-9) * step
    if cfg['clip']['tau'][0] < floor:
        raise ValueError(f'tau lower clip {cfg["clip"]["tau"][0]} below action step {floor}')
    for group, levels in LEVELS.items():
        table = cfg['adjustments'][group]
        if set(table) != levels:
            raise ValueError(f'{group} levels must be {sorted(levels)}')
        for level, values in table.items():
            if set(values) != set(TARGET):
                raise ValueError(f'{group}.{level} must set exactly {TARGET}')
    for p in cfg['red_light']['violator_probability'].values():
        if not 0 <= p <= 1:
            raise ValueError('violator probability outside [0,1]')
    if cfg['red_light']['jmDriveAfterRedTime_s'] <= 0:
        raise ValueError('jmDriveAfterRedTime_s must be positive for violators')
    if not 0 <= cfg['junction_conflict']['jmIgnoreFoeProb'] <= 1 or cfg['junction_conflict']['jmIgnoreFoeSpeed_mps'] < 0:
        raise ValueError('junction_conflict values out of range')
    return cfg


def load_drivers(path):
    with Path(path).open(newline='') as f:
        drivers = sorted(csv.DictReader(f), key=lambda r: r['driver_id'])
    if len({d['driver_id'] for d in drivers}) != len(drivers):
        raise ValueError('duplicate driver_id')
    return drivers


def driver_values(cfg, driver, base_seed):
    """Return the final values and their components for one driver."""
    rng = random.Random(seed_for(base_seed, 'driver', driver['driver_id']))
    out = {'driver_id': driver['driver_id']}
    for key in TARGET:
        adjustment = sum(cfg['adjustments'][g][driver[f]][key] for g, f in FIELD_OF.items())
        stream = random.Random(seed_for(base_seed, 'driver', driver['driver_id'], key)) if key in OWN_STREAM else rng
        noise = stream.gauss(0, cfg['defaults']['individual_sd'][key])
        raw = cfg['defaults'][key] + adjustment + noise
        lo, hi = cfg['clip'][key]
        out[key] = min(hi, max(lo, raw))
        out[key + '_demographic_adjustment'] = adjustment
        out[key + '_individual_term'] = noise
        out[key + '_clipped'] = not (lo <= raw <= hi)
    violator_p = cfg['red_light']['violator_probability'][driver['age_group']]
    violator = rng.random() < violator_p
    out['red_light_violator'] = violator
    out['jmDriveAfterRedTime'] = cfg['red_light']['jmDriveAfterRedTime_s'] if violator else None
    out['jmIgnoreFoeProb'] = cfg['junction_conflict']['jmIgnoreFoeProb'] if violator else None
    out['jmIgnoreFoeSpeed'] = cfg['junction_conflict']['jmIgnoreFoeSpeed_mps'] if violator else None
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path, default=ROOT / 'config/driver_profiles.yaml')
    parser.add_argument('--population', type=Path, default=ROOT / 'data/population/drivers_300.csv')
    parser.add_argument('--seed', type=int, default=None, help='defaults to simulation.base_seed')
    parser.add_argument('--output', type=Path, default=ROOT / 'data/population/driver_parameters.csv')
    args = parser.parse_args()
    cfg = load_config(args.config, cfg_step(args.config))
    seed = cfg['simulation']['base_seed'] if args.seed is None else args.seed
    drivers = load_drivers(args.population)
    rows = []
    for d in drivers:
        v = driver_values(cfg, d, seed)
        rows.append({**{k: d[k] for k in ['driver_id', 'age_group', 'gender', 'experience']}, **v})
    fields = list(rows[0])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    print(f'wrote {len(rows)} drivers to {args.output}')


def cfg_step(path):
    return yaml.safe_load(Path(path).read_text())['simulation']['step_length_s']


if __name__ == '__main__':
    main()
