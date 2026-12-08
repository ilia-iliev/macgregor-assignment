"""Run the whole pipeline: raw csv/ -> site/index.html."""

import build_tables
import clean
import hypotheses
import report

if __name__ == "__main__":
    for step in [clean, build_tables, hypotheses, report]:
        print(f"\n### {step.__name__}")
        step.main()
