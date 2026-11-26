# 01 — Dynamic A\* under an IDS alarm

## The problem I wanted to work on

In a static graph, A\* is a solved problem: the cost of an edge never changes, so
`f(n) = g(n) + h(n)` with a fixed `h` is optimal.

A network under an intrusion detection system is not static. Every step an attacker
takes raises the alarm level `L_t`, and a raised alarm makes the *same* edge more
expensive later. A path that looks cheap at step 0 can be the worst choice at step 5.
So the cost depends not on where you are, but on **how you got there**.

That is the part I wanted to model properly, so I wrote a cost model where the
alarm feeds back into the graph:

```
L_{t+1} = min(1, max(0, α·L_t + β·R_v + γ·M_uv + δ·S_uv))
α = 0.60   β = 0.20   γ = 0.15   δ = 0.10
```

- `R_v` — node risk, from criticality, privilege and IDS coverage
- `M_uv` — is this edge monitored
- `S_uv` — does this edge cross into another network segment

and a transition cost that includes a **quarantine penalty**: once `L_t > 0.75`,
moving into a node of criticality ≥ 4 costs 10 extra units.

```
c_t(u,v) = base_cost · (1 + λ·L_t·ids_coverage(v)) + Q_t(v)
```

The heuristic has to breathe with the alarm as well:

```
h(n, L_t) = h_static(n) · (1 + η·L_t·zone_sensitivity(n))
```

## What went wrong, and what I did

I asked an LLM to implement this. It produced a textbook A\* — correct for a static
graph, wrong for this one. Four errors, each with a code:

**E5 — wrong state representation.** It kept `state = node`. But arriving at the
same node at step 2 with alarm 0.2 is a different situation from arriving at step 6
with alarm 0.9: the remaining costs differ. The state has to be
`(node, step, alarm_bin)` with the alarm discretised into 5 bins. Without that, the
search happily returns a path that will become expensive halfway along it.

**E3 — static heuristic.** `h = 2.0`, a constant. The whole point of the model is
that the heuristic rises with the alarm; a constant one is not just inaccurate, it
is inadmissible in a way that hides the danger.

**E10 — quarantine rule missing.** The +10 penalty for entering a critical node
under a high alarm was simply not there. The search then routes through the most
sensitive nodes precisely when it should be avoiding them.

**E8 — consequence: sub-optimal paths.** Those three combine into a model that
reports an "optimal" path which is 92% more expensive than the real optimum in the
high-volatility scenario.

I rewrote the algorithm with the three-part state, the alarm-dependent heuristic and
the quarantine term. That is `src/dynamic_astar_fixed.py`.

## What the numbers say

12 scenarios, 20 to 50 nodes, three volatility levels. Comparing the raw LLM path
against the corrected one:

| Scenario | Nodes | Volatility | Static A\* | Corrected | Raw LLM | Gap |
|---|---|---|---|---|---|---|
| S1 | 20 | low | 39.33 | 38.91 | 39.33 | 1.07% |
| S2 | 20 | medium | 77.03 | 45.33 | 77.03 | 69.92% |
| S3 | 20 | high | 64.51 | 33.61 | 64.51 | 91.94% |
| S5 | 50 | medium | 139.19 | 111.56 | 127.16 | 13.98% |

The pattern is the interesting part: **the error grows with volatility.** In a calm
network the raw version is fine (1% off). Under a volatile alarm it is off by 92%.
A model that looks correct in the easy scenario and fails in the hard one is the worst
kind, because the easy test passes.

Note also that static A\* (Model A) does better than the raw LLM on S2 and S3 — the
LLM's "improvement" over a naive baseline was actually a regression.

## Files

```
src/dynamic_astar_raw_llm.py   the generated version, with the errors commented in place
src/fixed_code.py              corrected: 3-tuple state, dynamic h, quarantine penalty
results/results.csv            12 scenarios × 3 models
figures/cost_comparison.png    cost by scenario and volatility
figures/node_expansion.png     search effort
figures/optimality_gap.png     the gap, which is the real result
```

## Running it

```bash
cd 01-dynamic-astar/src
pip install numpy pandas matplotlib
python fixed_code.py
```

Generates the synthetic topologies, runs all 12 scenarios and writes
`results_reproduced.csv` plus the three figures. The original `results/results.csv`
is left untouched — the numbers in the table above come from it.

## What I would do differently

The discretisation into 5 alarm bins is coarse. It makes the state space small
enough for A\* to finish, but it means two genuinely different alarm levels (0.79 and
0.81) are the same state, and one of them triggers quarantine while the other does
not. A finer grid, or a continuous state with a different search, would be more
honest. I chose 5 because 10 made the search too slow to finish in the scenarios I
had.
