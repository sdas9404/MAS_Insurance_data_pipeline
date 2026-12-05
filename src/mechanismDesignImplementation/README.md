# Mechanism design for strategic trip reporting

Insurer (Stackelberg leader) announces a trip-reporting rule; 300 drivers (followers) choose which of their 10 trips to submit.
Uses the existing `low_density_1run_full` run only. No new SUMO runs.

    .venv/bin/python -m src.mechanismDesignImplementation.run_all
    .venv/bin/python -m pytest -q src/mechanismDesignImplementation/tests

Part 3 is the slow step: about 1 h 40 min of awake time on 8 cores in the saved run, mostly ladder cases where no
equilibrium is found. Keep the computer awake; Part 3 saves nothing until all its grid jobs finish.

Findings and comparison: `data/experiments/mechanismDesign/report.md`.

| Folder | Contents | Results in data/experiments/mechanismDesign/ |
|---|---|---|
| `shared/` | settings, data, trip scorer, rules, pricing, solver, metrics, charts | `00_trip_scorer/`, `decision_rules.json` |
| `part1_problem_size/` | step 1: how big is the hiding problem | `part1_problem_size/` |
| `part2_mechanism_design/` | step 2: truthfulness over all submissions, and its cost | `part2_mechanism_design/` |
| `part3_stackelberg_multiagent/` | steps 3 and 4: insurer search, learning drivers, participation, held-out trips, and a post hoc ladder check with learners | `part3_stackelberg_multiagent/` |
| `report/` | builds `data/experiments/mechanismDesign/report.md` | |
| `tests/` | unit tests, including equality with the repo's pricing functions | |

Literature: `docs/mechanism_design_literature_review.md`.
Needs numpy, pandas, pyarrow, scikit-learn, scipy and pytest (scikit-learn and scipy are not listed in `requirements.txt`).
