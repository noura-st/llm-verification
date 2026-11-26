# 02 — Zero-trust access policies as a weighted CSP

## The problem I wanted to work on

Zero-trust means "never trust, always verify": every access decision depends on the
user, the device, the network segment, the role, the time, the MFA state, the data
sensitivity and the current risk score.

Write those rules across a dozen teams and they stop agreeing with each other:

- Finance data is only reachable with MFA active.
- In maintenance mode, a sysadmin may reach it without MFA.
- But the critical database is *never* reachable without MFA, under any condition.
- In maintenance mode, finance and student-affairs cannot both be down.
- In incident mode, at least one of them *must* be isolated.

Those last four cannot all hold. The system locks up, and the person on call has to
decide which rule to bend at 3 a.m. under pressure.

That is a constraint satisfaction problem, and it is a good one because the hard part
is not finding *a* solution — it is finding the **cheapest way to break the fewest
rules**.

## How I modelled it

Each access decision is a variable `X_{user, resource, time}` over {permit, deny,
review}. Constraints split into two groups:

**Hard** — never violated. MFA on critical resources, separation of duties,
vendor access windows. If these cannot be satisfied, the scenario has no solution
and the answer is "escalate", not "relax".

**Soft** — can be violated at a cost. Operational convenience, least privilege,
availability preferences. Each has a weight, and the objective is to minimise total
risk cost.

The solver is a weighted CSP: MRV + degree heuristic for variable selection, forward
checking to prune, then branch and bound on cost, with a **5-second time limit**.

The scale: 8 resources, 6 roles, 6 network segments, 83 variables.

## What went wrong, and what I did

I asked an LLM to implement the solver. It produced something that never finishes.

**E2 — runtime error / infinite loop.** 83 variables with no pruning means a search
space of roughly 3^83. The generated code had no time limit and no bound, so it ran
until I killed it.

**E3 — no hard/soft split.** It put every rule into one `check_hard()` function. That
removes the entire point of the model: there is no way to say "this rule may bend,
that one may not", so the only outcomes are "satisfiable" or "fail".

**E10 — no objective function.** It found *a* satisfying assignment and returned it.
The cheapest relaxation and the most expensive one were equally acceptable to it.

**E11 — context error.** It ignored the system-wide modes entirely. `IncidentMode`
and `MaintenanceMode` are not per-variable choices; they change which constraints
apply. Leaving them out made the contradictory scenarios unsolvable in the wrong way.

The fix: two separate constraint functions, a real `total_cost` objective, system
modes lifted into the variable set, and a time limit so the search degrades
gracefully instead of hanging.

## What the numbers say

5 scenarios, each designed to be unsatisfiable under naive rules:

| Scenario | Expected | Solution found | Risk cost | Relaxed | Time |
|---|---|---|---|---|---|
| S1 | satisfiable | yes | 0 | none | 10.9 ms |
| S2 | needs soft relaxation | yes | 10 | C10 | 5002 ms |
| S3 | contradictory | **no** | — | none | 5004 ms |
| S4 | C7 can be relaxed | yes | 20 | C7 | 5000 ms |
| S5 | C14 may need relaxing | **no** | — | none | 5002 ms |

Two things worth reading off this table.

**The 5-second rows are the timeout, not the answer.** S2, S4 and S5 all hit the
limit — S2 and S4 found a good-enough solution before it, S3 and S5 correctly
reported no solution. That distinction matters: "no solution" and "ran out of time"
are not the same thing, and the original code could not tell them apart.

**S3 returning "no solution" is the correct result.** The contradictory scenario is
supposed to be unsatisfiable under hard constraints. A solver that returns *something*
for it is wrong, not clever.

## Files

```
src/starter_csp.py          CSP core: constraints, MRV, degree, forward checking
src/raw_llm_solution.py     generated version, with the four errors marked
src/fixed_solution.py       corrected solver, 5s limit, cost objective
results/results.csv         5 scenarios: cost, relaxed constraints, timing
results/scenarios.json      scenario definitions
results/constraints.json    hard and soft constraints with weights
results/users.csv, resources.csv, segments.csv   the instance
results/llm_error_log.csv   the error codes
figures/risk_maliyeti_grafik.png    relaxation cost by scenario difficulty
figures/calisma_suresi_grafik.png   solve time by scenario difficulty
```

## Environment

**Python 3.10+** with `pandas`, `matplotlib` and `seaborn`. The instance files
(`users.csv`, `resources.csv`, `segments.csv`, `constraints.json`, `scenarios.json`)
ship in `results/` and are copied across automatically.

Three of the five scenarios finish on the solver's five-second limit rather than on
optimality, so their reported relaxation is the best found within budget, not a
proven optimum.


## Where the next version could go

**Replacing the time limit with a bound.** Three of five scenarios terminate on the
clock rather than on optimality, which means the reported relaxation is "the best
found in five seconds" and would shift on slower hardware. A branch and bound with a
stronger initial upper bound would finish inside the budget and turn the answer into
a proven optimum instead of a time-boxed one. The limit is what made the solver usable
on 83 variables; it is also the one thing standing between this and a reproducible
result.

**Cost model calibration.** The soft-constraint weights are hand-picked. A real
deployment would derive them from incident history — how often a given relaxation
actually caused a problem. The structure would not change; only the numbers, and
therefore which constraint the solver chooses to bend first.

**Scaling the instance.** 83 variables with 3-value domains is already at the edge of
what plain backtracking handles in seconds. Adding time as a dimension (the same user
at 09:00 and at 02:00 are different decisions) multiplies the space by the number of
slots. That is where a real CSP library or a SAT encoding would earn its place.
