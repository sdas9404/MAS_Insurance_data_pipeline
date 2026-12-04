"""Generate the 300-driver synthetic population for the SUMO study.

Targets and their evidence grades are documented in
docs/population_demographics_review.md. Change a share here only together
with that document.

Age x gender shares come from the MTO Drivers' Annual Statistics 2021
(Ontario licensed drivers as at 31 Dec 2021; report L01F/L01M, pages 73-74).
G1 and G2 counts come from the same MTO report's composite licence class
table (DCS-L06) by age group and gender, scaled to the sample.

Output columns: driver_id, age_group, gender, experience, risk_nature.
Counts are fixed by largest-remainder rounding, so the marginals are exact.
"""
import argparse
import csv
import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SEED = 1001
N = 300

# MTO 2021, Ontario active licensed drivers as at 31 Dec 2021.
# Totals: report table DCS-L01F/L01M. Composite licence classes G1 and G2 by age
# group and gender: report table DCS-L06 (pages 88-126). Age bands: young 16-24,
# middle 25-64, old 65+.
MTO_TOTAL = 10_877_259
MTO_2021 = {  # (age_group, gender) -> total licensed drivers
    ('young', 'F'): 623_047,     # 16-17, 18-20, 21-24
    ('young', 'M'): 723_702,
    ('middle', 'F'): 3_616_290,  # 25-34 .. 60-64
    ('middle', 'M'): 3_808_341,
    ('old', 'F'): 1_019_086,     # 65-69 .. over 100
    ('old', 'M'): 1_086_793,
}
MTO_CLASS = {  # (age_group, gender) -> composite licence class counts
    ('young', 'F'): {'G1': 193_681, 'G2': 202_386},
    ('young', 'M'): {'G1': 182_381, 'G2': 239_959},
    ('middle', 'F'): {'G1': 222_388, 'G2': 217_547},
    ('middle', 'M'): {'G1': 127_428, 'G2': 182_681},
    ('old', 'F'): {'G1': 3_353, 'G2': 2_721},
    ('old', 'M'): {'G1': 5_221, 'G2': 5_266},
}

# Risk nature (risk-averse / risk-neutral / risk-seeking). The shares come from the
# Gemini deep-research synthesis, checked against its sources (review section 3.4):
#   young 16-24: Holt & Laury (2002) baseline as reported by Anderson & Mellor (2008),
#                p. 12 of the working paper: 66% averse, 26% neutral, 8% seeking
#                (212 subjects: undergraduates, MBA students and faculty).
#   middle 25-64 and old 65+: Dohmen et al. (2011), lottery experiment with 450
#                representative German adults, working-paper pp. 4 and 15:
#                78% averse, 13% neutral, 9% seeking. No 65+ figure was found,
#                so old uses the same split as middle.
# Risk depends on age band only. Gender effects on risk are handled in the parameter step.
RISK_BAND_SHARES = {
    'young': {'risk_averse': 0.66, 'risk_neutral': 0.26, 'risk_seeking': 0.08},
    'middle': {'risk_averse': 0.78, 'risk_neutral': 0.13, 'risk_seeking': 0.09},
    'old': {'risk_averse': 0.78, 'risk_neutral': 0.13, 'risk_seeking': 0.09},
}
RISK_SHARES = {(age, gender): RISK_BAND_SHARES[age] for (age, gender) in MTO_2021}


def largest_remainder(shares, n):
    """Round shares (summing to ~1) to integer counts summing to n."""
    total = sum(shares.values())
    raw = {k: v / total * n for k, v in shares.items()}
    counts = {k: math.floor(x) for k, x in raw.items()}
    short = n - sum(counts.values())
    for k in sorted(raw, key=lambda k: raw[k] - counts[k], reverse=True)[:short]:
        counts[k] += 1
    return counts


def cell_counts():
    shares = {k: total / MTO_TOTAL for k, total in MTO_2021.items()}
    return largest_remainder(shares, N)


def class_counts(cells, licence):
    """Allocate a composite licence class (G1 or G2) across cells, scaled from MTO shares."""
    expected = {k: cells[k] * MTO_CLASS[k][licence] / MTO_2021[k] for k in cells}
    target = round(sum(expected.values()))
    counts = largest_remainder(expected, target)
    for k, c in counts.items():
        assert c <= cells[k], k
    return counts


def build(seed=SEED):
    rng = random.Random(seed)
    # Separate stream for risk labels, so the other columns are unchanged when risk is set.
    rng_risk = random.Random(seed + 1)
    cells = cell_counts()
    assert sum(cells.values()) == N
    g1 = class_counts(cells, 'G1')
    g2 = class_counts(cells, 'G2')
    rows = []
    for (age, gender), n in cells.items():
        k = (age, gender)
        assert g1[k] + g2[k] <= n, k
        if RISK_SHARES is None:
            risk_labels = [''] * n
        else:
            risk_labels = []
            for label, c in largest_remainder(RISK_SHARES[k], n).items():
                risk_labels += [label] * c
            rng_risk.shuffle(risk_labels)
        cell_rows = [{'age_group': age, 'gender': gender, 'risk_nature': r,
                      'experience': 'G'} for r in risk_labels]
        rng.shuffle(cell_rows)
        for r in cell_rows[:g1[k]]:
            r['experience'] = 'G1'
        for r in cell_rows[g1[k]:g1[k] + g2[k]]:
            r['experience'] = 'G2'
        rows += cell_rows
    rng.shuffle(rows)
    for i, r in enumerate(rows, start=1):
        r['driver_id'] = f'D{i:03d}'
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=ROOT / 'data/population/drivers_300.csv')
    parser.add_argument('--seed', type=int, default=SEED)
    args = parser.parse_args()
    rows = build(args.seed)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    fields = ['driver_id', 'age_group', 'gender', 'experience', 'risk_nature']
    with args.output.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows({k: r[k] for k in fields} for r in rows)
    print(f'wrote {len(rows)} drivers to {args.output}')


if __name__ == '__main__':
    main()
