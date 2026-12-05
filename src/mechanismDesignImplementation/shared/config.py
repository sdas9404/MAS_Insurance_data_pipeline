"""Frozen settings and decision rules. Written to data/experiments/mechanismDesign/decision_rules.json
before any mechanism result is computed."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "data/experiments/mechanismDesign"
SCORER_DIR = OUT / "00_trip_scorer"
PART1 = OUT / "part1_problem_size"
PART2 = OUT / "part2_mechanism_design"
PART3 = OUT / "part3_stackelberg_multiagent"
DRIVERS = ROOT / "data/population/drivers_300.csv"
RF_MAIN = ROOT / "data/experiments/low_density_1run_full/risk_models/final_rf/driver_risk_classification.csv"

BASE_PREMIUM = 500.0
LAM, R_MIN, R_MAX = 1.0, 0.80, 1.30
N_TRIPS = 10
SCORERS = ["rf", "logreg", "rf_shallow"]   # rf primary, logreg planned sensitivity, rf_shallow added later (see amendments)
PRICINGS = ["bonus_malus", "ladder"]       # bonus_malus is primary
K_GRID = [5, 6, 7, 8, 9, 10]
V_LABELS = ["p70", "p80", "p90", "p95", "p100", "one"]
LOSS_RATES = [0.0, 0.02, 0.05, 0.10]
W_GRID = [0.5, 1.0, 2.0]
DELTA_BY_NATURE = {"risk_averse": 2.2, "risk_neutral": 1.1, "risk_seeking": 0.55}  # currency per hidden trip
PRIVACY_DELTA = -1.1
COST_SETTINGS = ["nature_x0", "nature_x0.5", "nature_x1", "nature_x2", "equal", "privacy"]
MAIN = {"scorer": "rf", "pricing": "bonus_malus", "cost": "nature_x1", "loss": 0.05, "w": 1.0}
N_DRAWS = 30
SELECTION_SEED, EVALUATION_SEED = 1000, 2000
GAIN_TOL = 1e-6
T1_THRESHOLD = 0.02 * BASE_PREMIUM
BOOTSTRAPS = 5000
LEARN_ROUNDS, LEARN_SEEDS, LEARN_ALPHA = 3000, 20, 0.1
LEARN_EPS_START, LEARN_EPS_END = 0.3, 0.01
OUTSIDE_PRICES = [500.0, 550.0, 600.0]

RULE_TEXT = {
    "T1_problem_size": "Others honest; one driver submits the average of submitted trips and hides the 3 worst (k<=7). "
                       "Minor if the median bonus-malus premium saving is under 2% of base premium (10).",
    "T2_truthfulness": "best-(k,v) passes if no driver gains more than 1e-6 over submitting everything, over all subsets, "
                       "every (k,v), both pricing schemes and both scorers.",
    "T3_cost": "Pricing error = mean |premium - all-10 honest premium| under the same scorer and pricing scheme. "
               "Harm = mean over drivers who lost a trip of max(0, premium - premium had nothing been lost, others fixed).",
    "T4_anticipation": "Naive and anticipating insurers pick (k,v) under the plain threshold on selection loss draws; both "
                       "picks are scored on separate evaluation draws with strategic drivers. Report the size of the "
                       "difference J(naive)-J(anticipating) with a 95% driver bootstrap interval. Naive ties are averaged.",
    "T5_choice": "Each rule picks (k,v) with the lowest J = error + w*harm on selection draws (ties: larger k, then larger v). "
                 "Rules are compared on evaluation draws. If the 95% interval of a J difference includes 0 they are "
                 "reported as indistinguishable.",
    "naive_comparison_loss": "Naive vs anticipating is read only at loss rates above 0.",
    "robustness": "A conclusion is called robust only if it holds for both planned trip scorers (rf, logreg).",
    "amendment_1": "Added after the first Part 1 run (post hoc): rf_shallow (max_depth 3, min_samples_leaf 50, fixed), because the size of the hiding gain was found to depend on forest depth. No threshold or primary choice changed.",
}


def cost_delta(setting: str, natures):
    """Net cost per hidden trip for each driver."""
    import numpy as np
    base = np.array([DELTA_BY_NATURE[n] for n in natures])
    if setting.startswith("nature_x"):
        return base * float(setting.split("x")[1])
    if setting == "equal":
        return np.full(len(base), base.mean())
    if setting == "privacy":
        return np.full(len(base), PRIVACY_DELTA)
    raise ValueError(setting)


def write_rules():
    OUT.mkdir(parents=True, exist_ok=True)
    keys = ["BASE_PREMIUM", "LAM", "R_MIN", "R_MAX", "SCORERS", "PRICINGS", "K_GRID", "V_LABELS", "LOSS_RATES", "W_GRID",
            "DELTA_BY_NATURE", "PRIVACY_DELTA", "COST_SETTINGS", "MAIN", "N_DRAWS", "SELECTION_SEED", "EVALUATION_SEED",
            "GAIN_TOL", "T1_THRESHOLD", "BOOTSTRAPS", "LEARN_ROUNDS", "LEARN_SEEDS", "LEARN_ALPHA", "LEARN_EPS_START",
            "LEARN_EPS_END", "OUTSIDE_PRICES", "RULE_TEXT"]
    (OUT / "decision_rules.json").write_text(json.dumps({k: globals()[k] for k in keys}, indent=2))
