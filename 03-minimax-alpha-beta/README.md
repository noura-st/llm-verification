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
| S10 | 75 | D1 | D1 | 329 | 43 | 12 | 11.1 ms |

**Move ordering: 329 nodes down to 49, same decision.** That is the 6.7× reduction,
and it is the clean result — pruning does not change what the search finds, only how
much work it does to find it.

**The heuristic difference column is all zeros, and I should be honest about that.**
Across these 10 scenarios, `heuristic_bad` and `heuristic_fixed` picked the same
decision (D1 or D3). So the sabotage did not change the outcome in this test set.

That does not mean the fix is pointless — it means **these scenarios do not
discriminate between the two heuristics.** The decision points where the heuristic
matters would be positions where the call is mid-rapport-building and the remaining
depth is short enough that the leaf evaluation decides. My scenarios start at a given
risk level and the depth budget is large enough that the search reaches a terminal
node every time, so the heuristic is barely consulted.

That is a design flaw in the experiment, not a failure of the fix. A better test
would set the depth limit low relative to the conversation length, so the leaf
evaluation is what decides.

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
figures/heuristik_farki.png         the heuristic comparison (all zeros — see above)
```

## Running it

```bash
cd 03-minimax-alpha-beta
pip install pandas matplotlib
python src/fixed_solution.py
```

## What I would do differently

Two things, both honest.

**The scenario design does not test the heuristic.** As above: the search reaches
terminal nodes, so the leaf evaluation never decides anything. I would shrink the
depth limit to force the heuristic to matter, and pick positions right after a
rapport-building move, which is where a bad heuristic should mislead the search most.

**`heuristic_bad` may be too obviously bad.** It treats rapport as a positive signal,
which is a strawman — a real poisoned heuristic would be subtler, penalising
verification as "friction" or treating urgency as "importance". A subtler sabotage
would be a better test of whether the verification approach catches it.
