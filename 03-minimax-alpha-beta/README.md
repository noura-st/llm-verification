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

**The heuristic difference is zero in all 10 scenarios, and I should be honest
about that.** `heuristic_bad` and `heuristic_fixed` picked the same decision every
time. The sabotage did not change the outcome in this test set.

That does not mean the fix is pointless — it means **these scenarios do not
discriminate between the two heuristics.** The heuristic only decides anything when
the search hits the depth limit instead of a terminal node. With `SEARCH_DEPTH = 4`
and terminal states reachable in fewer plies, the leaf evaluation is barely
consulted, so both heuristics are effectively bypassed.

That is a flaw in the experiment design, not in the fix. A better test would shorten
the depth budget relative to the conversation length, and pick positions right after
a rapport-building move, which is where a bad heuristic should mislead the search
most.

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
