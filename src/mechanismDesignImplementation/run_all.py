"""Rebuild everything: .venv/bin/python -m src.mechanismDesignImplementation.run_all"""
from .part1_problem_size import run as part1
from .part2_mechanism_design import run as part2
from .part3_stackelberg_multiagent import ladder_learning_check
from .part3_stackelberg_multiagent import run as part3
from .report import build_report
from .shared import scorer


def main():
    scorer.main()
    part1.main()
    part2.main()
    part3.main()
    ladder_learning_check.main()
    build_report.main()


if __name__ == "__main__":
    main()
