# Verifying LLM Output with Classical AI

Six experiments on one question: **when a language model writes the algorithm, how
do you know it is right?**

`Python` · `A*` · `CSP` · `minimax` · `first-order logic` · `STRIPS` · `Bayes/POMDP` · **6 experiments** · **every table reproducible from code**

Each one takes a classical AI technique, has a model implement it, finds the
specific ways that implementation is wrong — wrong state representation, static
heuristics where they should be dynamic, missing cost terms, unguarded recursion —
fixes them, and measures what the fix was worth.

Every experiment ships the broken version next to the fixed one, an error log with
a code per failure, the result table, and the figures the code generates.

| # | Experiment | Technique | What the model got wrong |
|---|---|---|---|
| [01](01-dynamic-astar) | Dynamic A* under an IDS alarm | A*, dynamic cost, quarantine penalty | State was `node`, not `(node, step, alarm)` → paths that turn expensive halfway |
| [02](02-weighted-csp) | Zero-trust access policies | Weighted CSP, MRV + forward checking | No hard/soft split, no cost objective, no time limit → never terminates |
| [03](03-minimax-alpha-beta) | Vishing defence as a game | Minimax, alpha-beta, move ordering | Trusted a sabotaged heuristic; no move ordering |
| [04](04-first-order-logic) | Social-engineering text analysis | FOL, Horn clauses, forward/backward chaining | Cyclic rules; unsafe negation treated unknown as safe |
| [05](05-planning-verification) | Agent plan validation | STRIPS, HTN, symbolic verification | Plans that skip preconditions, ignore tool failure |
| [06](06-bayes-pomdp) | Acting under uncertainty | Bayes nets, value of information, POMDP | Treated a noisy alarm as proof; never gathered information |

## Why this is worth a look

Not because a model makes mistakes — because the mistakes are **systematic and
repeat across problem types.** The same three failures appear in more than one
experiment:

**The state is under-specified.** In 01 and 05 the model tracks the current node or
the current action, but not the history that changes future cost. One bug wearing
two costumes.

**The cost function is missing a term.** 01 forgets the quarantine penalty, 02
forgets the objective entirely, 06 forgets the cost of a false alarm.

**The loop is unguarded.** 02 and 04 both hang, for the same reason: nothing tracks
what has already been visited.

Once you know the pattern the fix is quick, and that is the useful takeaway: code
that looks plausible needs a reviewer who knows where to look, not one who reads
line by line.

## Results at a glance

**01 — Dynamic A\*** (12 scenarios, 20–150 nodes): the static baseline costs up to
**142% more** than the corrected model, and the gap widens with alarm volatility —
1% at low, 92% at high on the small graph. The raw LLM code is sometimes better
than the baseline and sometimes worse; it carries half the idea and applies it
wrongly, which is harder to catch than having no idea at all.

**02 — Weighted CSP** (5 scenarios, 83 variables): the corrected solver answers in
**10.9 ms**; the raw version, without a bound or a time limit, does not terminate on
the same instance. Three of five scenarios finish on the clock rather than on
optimality, so the reported relaxation is the best found within budget — the README
says which of the two it is in each row.

**03 — Alpha-beta** (10 scenarios): move ordering cuts expanded nodes from **329
to 49** with no change in the decision. The sabotaged heuristic and the fixed one
also chose identically in all 10 — a property of the test set, not of the two
heuristics: at depth 4 the search reaches terminal states before the leaf evaluation
is asked, so the table isolates the ordering effect and leaves the heuristic question
open.

**04 — First-order logic** (4 rule sets): the fixed set produces **0
contradictions** and 45 facts, against 8 contradictions and 848 facts from the naive
chaining loop. Either fix alone is insufficient: safe chaining on broken rules is
fast and wrong, correct rules with naive chaining never terminate.

**05 — Plan verification** (8 scenarios × 5 structures): precondition checking
catches E3/E4/E7 but cannot catch a premature success claim — that failure is a
claim about the world, not about the plan, and no static check can see it.

**06 — Bayes / POMDP** (12 scenarios × 9 structures): the value-of-information
calculation says, in numbers, what experienced responders know: sometimes the
correct response to an alarm is *not to act on it yet*, and sometimes it is to act
immediately because the test costs more than the uncertainty it removes.

## What is in each folder

```
01-dynamic-astar/
├── README.md          the problem, the failure, the fix, the numbers
├── src/
│   ├── raw_llm_code.py    what the model produced
│   └── fixed_code.py      the corrected implementation
├── results/           raw measurement output
└── figures/           plots generated from those results
```

02–04 also include the starter module the fix imports, so everything runs
standalone. 05 and 06 were notebook-only; the code is extracted and kept in cell
order.

## Environment

**Python 3.10+** with `numpy`, `pandas`, `matplotlib` and `seaborn`. Nothing else —
no GPU, no datasets to download, no API keys. Experiments 01, 02 and 03 generate
their own inputs on every run.

| # | Module | What it does |
|---|---|---|
| 01 | `01-dynamic-astar/src/fixed_code.py` | 12 scenarios, generates synthetic topologies |
| 02 | `02-weighted-csp/src/fixed_solution.py` | 5 scenarios, 83 variables |
| 03 | `03-minimax-alpha-beta/src/fixed_solution.py` | 10 scenarios at depth 4 |
| 05 | `05-planning-verification/src/planning_verification.py` | planner + verifier + recovery |
| 06 | `06-bayes-pomdp/src/bayes_pomdp_decision.py` | belief update, VOI, decision table |

Experiment 04 is Prolog rule files rather than a Python script.

**Reproducibility.** 01 and 03 regenerate their README tables exactly — 72 and 50
cells checked against a fresh run. Scenario S10 in 03 randomises its own inputs, so
a seed is pinned in the script to keep that row stable; without it the row changes
every run.

## Licence

MIT — see [LICENSE](LICENSE).
