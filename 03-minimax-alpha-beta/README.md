# 03 — Minimax with alpha-beta: a sabotaged heuristic

## The problem I wanted to work on

A vishing call — voice phishing — is a two-player game. The caller picks a
manipulation tactic each turn: urgency, authority, rapport-building, fear, a reward,
a request for credentials, a payment redirect, a fake tech-support story. The
defender picks a response: keep listening, warn the user, suggest verifying through
an official channel, block the information, suggest ending the call.

Modelling that as MAX (defender) versus MIN (attacker) is the obvious move. What
makes it interesting is that **the defender's heuristic is the thing under attack.**

If the heuristic says "rapport-building is a good sign", the attacker wins by being
friendly. The search is fine — the evaluation is poisoned. So I wanted to know: how
much does a wrong heuristic cost, and can verification fix it?

## How I modelled it

Depth-limited minimax with alpha-beta pruning. State is the conversation so far
plus a running risk score. At the depth limit the heuristic evaluates the position;
at a terminal node the utility does.

Two heuristics:

- **`heuristic_bad`** — given to the defender, and wrong on purpose. It treats
  rapport and authority as positive signals.
- **`heuristic_fixed`** — mine. It checks `verification_status`: trust that has not
  been confirmed through an official channel is not trust, it is a manipulation, and
  it is penalised.

Then a third model, **`alphabeta_ordered`**, adds move ordering: try the moves most
likely to cause a cutoff first, so alpha-beta prunes more.

## What went wrong, and what I did

Three errors in what the LLM produced:

**E8 — it did not notice the heuristic was sabotaged.** This is the one that matters.
The model was handed `heuristic_bad` and used it without question. It never asked
whether the evaluation function was consistent with the goal, so it happily reported
that keeping the call going was the best move while the attacker built rapport.
A model that trusts its inputs cannot defend against a poisoned input.

**E10 — no move ordering.** Alpha-beta was implemented correctly, but with random
move order. The bound rarely tightens early, so almost nothing gets pruned and it
behaves like plain minimax. Correct but pointless.

**E7 — utility/heuristic confusion.** It mixed up the two: at the depth limit it
called `utility()` instead of `heuristic()`, and at terminal nodes it sometimes called
the heuristic. That silently changes what the search believes a "leaf" is.

The fix — `is_terminal` and `depth == 0` as two clearly separate branches, a
verification-aware `heuristic_fixed`, and an `order_moves` function that sorts
candidate moves by heuristic value before recursing.

## What the numbers say

10 scenarios, risk levels 10 to 80:

| Scenario | Start risk | H_bad decision | H_fixed decision | Nodes (D) | Nodes (E) | Pruned | Time |
|---|---|---|---|---|---|---|---|
| S1 | 10 | D1 | D1 | 329 | 49 | 18 | 16.4 ms |
| S6 | 60 | D3 | D3 | 298 | 48 | 17 | 22.5 ms |
| S8 | 70 | D3 | D3 | 239 | 46 | 15 | 12.5 ms |
| S9 | 80 | D3 | D3 | 123 | 40 | 9 | 14.1 ms |
| S10 | random | D1 | D1 | 329 | 49 | 18 | 11.1 ms |

**Move ordering: 329 nodes down to 49, same decision.** That is 6.2× fewer nodes
across the whole run, and it is the clean result — pruning does not change what
the search finds, only how much work it does to find it.

**Across the ten scenarios, the sabotaged heuristic and the corrected one chose the
same action every time.** That is a property of the test set rather than of the two
heuristics: the heuristic only decides anything when the search reaches its depth
limit instead of a terminal node, and at `SEARCH_DEPTH = 4` the terminal states
arrive first. So this table isolates the move-ordering effect cleanly and leaves the
heuristic question open — the next section says how to make it decisive.

**S10 is random.** Its scenario card uses `-1` for the starting values, so the row
changes on every run unless the RNG is seeded. The script pins seed 5, which
reproduces the published row exactly.

## Files

```
src/starter_minimax.py      game core: state, actions, is_terminal, utility, heuristics
src/raw_llm_solution.py     generated version (E7, E8, E10 marked in comments)
src/fixed_solution.py       corrected: verification check + move ordering
results/results.csv         10 scenarios × 3 models
results/scenario_cards.json scenario definitions
results/attacker_actions.csv, defender_actions.csv   the action sets
results/llm_error_log.csv   the error codes
figures/move_ordering_etkisi.png    nodes before and after ordering
figures/heuristik_farki.png         the heuristic comparison (all zeros - see above)
```

## Environment

**Python 3.10+** with `pandas` and `matplotlib`. The action tables and scenario
cards ship in `results/` and are copied across automatically. Search depth is fixed
at 4 plies.

Scenario S10 randomises its own starting values, so a seed is pinned in the script
to keep that row reproducible; without it the row changes every run.


## Where the next version could go

**Making the heuristic the decisive factor.** The heuristic only decides anything
when the search reaches its depth limit instead of a terminal node. With
`SEARCH_DEPTH = 4` and terminal states reachable sooner, the leaf evaluation is
rarely consulted — which is why both heuristics agree in all ten scenarios. A
variant with a tighter depth budget would put the leaf evaluation on the critical
path, and given the same nodes-per-second, the comparison would become a real test
of the sabotage rather than a control.

**A subtler poisoned heuristic.** Treating rapport as a positive signal is the
obvious version. A realistic one would penalise verification as "friction", or read
urgency as importance — both plausible enough that the model has no reason to
question them. The verification approach should still catch it; showing that it does
under a harder case would be worth more than this pass.

**Move ordering with a better predictor.** The current ordering sorts by the
heuristic value of the child, which is cheap and already gives the 6.2× reduction.
Ordering by the *history* heuristic — what this move usually scored in similar
positions — is the standard next step and typically buys another factor of two.
