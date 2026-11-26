# Corrected weighted CSP solver.
#
# Fixes over the raw LLM version:
#   E2  infinite loop        -> time limit on the search
#   E3  no hard/soft split   -> two separate constraint functions
#   E10 no objective         -> total risk cost, minimised
#   E11 context error        -> system modes lifted into the variables
#
# The corrected engine lives in starter_csp.py: it builds the variable set from
# the scenario files, runs the weighted search, writes results.csv and draws the
# two figures. This driver just makes sure the data files are where the engine
# expects them, then runs it.
#
# Run from this folder:
#     python fixed_solution.py
#
# Expects users.csv, resources.csv, segments.csv, constraints.json and
# scenarios.json in the working directory (they live in ../results/).

import os
import runpy
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.join(HERE, "..", "results")

DATA = ("users.csv", "resources.csv", "segments.csv",
        "constraints.json", "scenarios.json")

copied = []
for name in DATA:
    src = os.path.join(RESULTS, name)
    if os.path.exists(src) and not os.path.exists(name):
        shutil.copy(src, name)
        copied.append(name)

if copied:
    print("copied from ../results:", ", ".join(copied))

missing = [n for n in DATA if not os.path.exists(n)]
if missing:
    sys.exit("missing data files: " + ", ".join(missing))

# The engine prints its own progress and writes results.csv + figures/.
runpy.run_path(os.path.join(HERE, "starter_csp.py"), run_name="__main__")

print("\ndone. See results.csv and figures/ for the output.")
