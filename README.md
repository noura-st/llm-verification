# Verifying LLM Output with Classical AI

Six experiments on one question: **when an LLM writes the algorithm, how do you
know it is right?**

Each experiment takes a classical AI technique, asks a language model to implement
it, then finds the specific ways the generated code fails — wrong state
representation, static heuristics where they should be dynamic, missing cost terms,
infinite recursion — fixes them, and measures the difference.

Every experiment ships the broken version next to the fixed one, an error log with
a code per failure, the result table, and the figures.

| # | Experiment | Technique | What the LLM got wrong |
|---|---|---|---|
| [01](01-dynamic-astar) | Dynamic A* under an IDS alarm | A*, dynamic cost, quarantine penalty | State was `node`, not `(node, step, alarm)` → sub-optimal paths |
| [02](02-weighted-csp) | Zero-trust access policies | Weighted CSP, MRV + forward checking | No hard/soft split, no cost function → infinite loop |
| [03](03-minimax-alpha-beta) | Vishing defence as a game | Minimax, alpha-beta, move ordering | Trusted a sabotaged heuristic; no move ordering |
| [04](04-first-order-logic) | Social-engineering text analysis | FOL, Horn clauses, forward/backward chaining | Cyclic rules → infinite loop; unsafe negation |
| [05](05-planning-verification) | Agent plan validation | STRIPS, HTN, symbolic verification | Plans that skip preconditions, ignore tool failure |
| [06](06-bayes-pomdp) | Intervention under uncertainty | Bayes nets, value of information, POMDP | Treated a noisy alarm as proof; no information gathering |

## Why this is worth a look

The interesting part is not that an LLM makes mistakes — it is that the mistakes
are **systematic and repeated across problem types**. The same failure mode shows
up in three separate experiments:

- **The state is under-specified.** In 01 and 05 the model tracks the current node
  or the current action, but not the history that changes future cost. This is one
  bug wearing two costumes.
- **The cost function is missing a term.** 01 forgets the quarantine penalty, 02
  forgets the objective function entirely, 06 forgets the cost of a false alarm.
- **The loop is not guarded.** 02 and 04 both hang, and both hang for the same
  reason: nothing tracks what has already been visited.

Once you know the pattern, the fix is quick — and that is the useful takeaway.
A model that produces plausible-looking code needs a reviewer who knows what to
look for, not a reviewer who reads line by line.

## Results at a glance

**01 — Dynamic A\*** (12 scenarios, 20–50 nodes): the raw LLM path costs up to
**91.9% more** than the corrected one in high-volatility scenarios.

**02 — Weighted CSP** (5 scenarios): the corrected solver finds a solution in
**10.9 ms** where the raw version does not terminate at all.

**03 — Alpha-beta** (10 scenarios): move ordering cuts expanded nodes from **329
to 49** (6.7×) and still reaches the same decisions.

**04 — First-order logic** (4 rule sets): the fixed rule set produces **0
contradictions** and 45 facts, against 8 contradictions and 848 facts from the
naive chaining loop.

**05 — Plan verification**: 8 scenarios × 5 plan structures, comparing failure
detection across raw LLM plans, STRIPS, HTN and local repair.

**06 — Bayes / POMDP**: 12 scenarios × 9 structures, expected utility of acting
versus gathering information first.

## What is in each folder

```
01-dynamic-astar/
├── README.md          the problem, the failure, the fix, the numbers
├── src/
│   ├── dynamic_astar_raw_llm.py    what the model produced
│   └── dynamic_astar_fixed.py      the corrected implementation
├── results/           raw measurement output (CSV)
└── figures/           plots generated from those results
```

Folders 02–04 also include the starter module the fix imports, so the code runs
standalone. 05 and 06 were notebook-only; the code is extracted and kept as-is.

## Running it

Python 3.10+ with `numpy`, `pandas`, `matplotlib`, `seaborn`. All five runnable
experiments were executed before publishing; each writes its own results file and
figures.

```bash
cd 01-dynamic-astar/src
python fixed_code.py
```

The scripts generate their own inputs (synthetic topologies, scenario cards), so
nothing has to be set up first. 02 and 03 copy their data files from `../results/`
automatically.

| Experiment | Entry point |
|---|---|
| 01 | `01-dynamic-astar/src/fixed_code.py` |
| 02 | `02-weighted-csp/src/fixed_solution.py` |
| 03 | `03-minimax-alpha-beta/src/fixed_solution.py` |
| 05 | `05-planning-verification/src/planning_verification.py` |
| 06 | `06-bayes-pomdp/src/bayes_pomdp_decision.py` |

Experiment 04 is Prolog rule files, not a Python script — load them in SWI-Prolog,
or read them alongside the Python chaining engine in `starter_fol` (in the
notebook-derived sources).

Scripts that reproduce a measurement write `results_reproduced.csv` so they cannot
overwrite the original `results/results.csv` that the numbers above come from.

## Licence

MIT — see [LICENSE](LICENSE).
