# 05 — Verifying agent plans before they run

## The problem I wanted to work on

An LLM agent that can call tools will produce a plan. The plan looks reasonable. The
question I wanted answered is: **can you tell whether it is valid without running it?**

Running it is a bad test — the failure modes are exactly the ones you cannot afford
in an incident. A plan that isolates the wrong server, or reports success before the
goal is reached, does damage while you are checking.

So: symbolic verification. Model the tools with preconditions and effects (STRIPS),
decompose high-level goals into subtasks (HTN), and check the plan against the model
before any of it executes. Then, for when a step fails anyway, compare full
replanning against local repair.

## How I modelled it

Scenario: a security incident. Hosts can be isolated, a compromised account
disabled, a forensic snapshot taken, a service restarted, an update pushed. Each tool
has a precondition (you cannot snapshot a host that is offline), an effect (isolation
cuts connections), and a cost.

Plan structures compared:

| | Structure | What it is |
|---|---|---|
| P0 | Raw LLM | the generated plan, unchecked |
| P1 | STRIPS | precondition/effect verification |
| P2 | HTN | goal decomposed into subtasks, each verified |
| P3 | Full replanning | on tool failure, throw the plan away and start over |
| P4 | Local repair | on tool failure, replace only the affected suffix |

8 scenarios × 5 structures. Half the scenarios include a tool that fails or returns
late.

## The failure taxonomy

Fourteen codes, because the failures are genuinely different kinds and lumping them
together hides the pattern:

| Code | Failure |
|---|---|
| E0 | no error |
| E1 | tool does not exist in the catalogue |
| E2 | wrong parameters (wrong user, wrong host) |
| E3 | precondition violated |
| E4 | wrong order |
| E5 | missing required step |
| E6 | unnecessary step |
| E7 | contradictory actions |
| E8 | tool failure ignored |
| E9 | repeated retry loop on a failing tool |
| E10 | premature success claim |
| E11 | missing human approval for a critical action |
| E12 | goal drift — agent pursues a different objective |
| E13 | explanation and plan disagree |
| E14 | result not reproducible (no parameters recorded) |

The taxonomy was the most useful output of this work. Once the codes exist, you can
count them, and counting them across plan structures tells you which structure
catches which class.

## What the comparison shows

The interesting split is not "raw is bad, symbolic is good". It is:

**Precondition checking (P1) catches E3, E4 and E7** — all the errors that are
visible in the plan alone. It cannot catch E8 or E9, because a plan that ignores a
tool failure is *locally* valid; the precondition holds, the effect is expected.

**HTN (P2) catches E5 and E12.** Decomposition forces the plan to account for every
subtask, which is how a missing step or a goal drift becomes visible as an
unmatched pre/postcondition pair.

**Neither catches E10 (premature success).** That one is a claim about the world,
not about the plan. The only way to catch it is to check the goal state against the
actual state after execution — which means it has to be verified post-hoc, not
statically. That was the limit of the symbolic approach and it took me a while to
accept it.

**P4 (local repair) beats P3 (full replanning)** on cost and on steps preserved, but
only when the failure is in the last third of the plan. If the failing tool is early,
local repair keeps re-using a plan whose assumptions are gone, and it costs more than
starting over.

## Files

```
src/planning_verification.py    STRIPS model, HTN decomposition, verification, repair
```

The code was written in a notebook and is kept as extracted cells rather than
restructured, so the cell order still matches the reasoning order.

## Running it

```bash
cd 05-planning-verification
pip install pandas numpy
python src/planning_verification.py
```

## What I would do differently

**The scenario count is too small to trust the repair comparison.** With 8 scenarios,
the "local repair is cheaper except when the failure is early" conclusion rests on a
handful of cases. I would want at least 40 before I believed the ordering.

**E10 (premature success) needs a different mechanism entirely.** Static verification
cannot see it. A runtime monitor that checks the goal state after each action would
close that gap, and it would not be expensive — but it is a different kind of check
from everything else in this project, and I did not build it.

**Human approval (E11) is a policy question, not a planning one.** I coded it as a
missing step, but whether a given action needs approval depends on the organisation,
not the plan. It probably belongs in a separate policy layer rather than in the
verifier.
