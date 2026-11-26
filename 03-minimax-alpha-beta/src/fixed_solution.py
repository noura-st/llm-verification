# Corrected minimax / alpha-beta implementation.
#
# Fixes over the raw LLM version:
#   E7  utility/heuristic confusion -> is_terminal and depth == 0 are separate branches
#   E8  sabotaged heuristic accepted -> verification-aware heuristic_fixed
#   E10 no move ordering             -> order_moves() before recursing
#
# This file is a driver: it runs every scenario through the sabotaged heuristic,
# the fixed one, and then with and without move ordering, and reports the
# comparison.
#
# Run from this folder:
#     python fixed_solution.py
#
# Expects attacker_actions.csv, defender_actions.csv and scenario_cards.json in
# the working directory. They are in ../results/ and are copied across if needed.

import json
import os
import shutil

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.join(HERE, "..", "results")
for name in ("attacker_actions.csv", "defender_actions.csv", "scenario_cards.json"):
    src = os.path.join(RESULTS, name)
    if os.path.exists(src) and not os.path.exists(name):
        shutil.copy(src, name)

import pandas as pd
import starter_minimax as sm
from starter_minimax import (
    apply_action,
    create_initial_state,
    heuristic_bad,
    heuristic_fixed,
)

DEPTH = 6
DEFENDER = list(sm.defender_df.index)
ATTACKER = list(sm.attacker_df.index)


def search_with_metrics(state, depth, heuristic_fn, use_ordering):
    """Alpha-beta that also returns the action chosen and the node counts."""
    sm.expanded_nodes = 0
    sm.pruned_nodes = 0

    def recurse(node, d, alpha, beta, maximizing):
        sm.expanded_nodes += 1

        is_term, _ = sm.is_terminal(node)
        if is_term:
            return sm.utility(node), None
        if d == 0:
            return heuristic_fn(node), None

        if maximizing:
            best, best_action = float("-inf"), None
            actions = DEFENDER
            if use_ordering:
                actions = sm.order_moves(node, DEFENDER, "MAX", heuristic_fn)
            for action in actions:
                child = apply_action(node, action, "MAX")
                score, _ = recurse(child, d - 1, alpha, beta, False)
                if score > best:
                    best, best_action = score, action
                alpha = max(alpha, score)
                if beta <= alpha:
                    sm.pruned_nodes += 1
                    break
            return best, best_action

        best, best_action = float("inf"), None
        actions = ATTACKER
        if use_ordering:
            actions = sm.order_moves(node, ATTACKER, "MIN", heuristic_fn)
        for action in actions:
            child = apply_action(node, action, "MIN")
            score, _ = recurse(child, d - 1, alpha, beta, True)
            if score < best:
                best, best_action = score, action
            beta = min(beta, score)
            if beta <= alpha:
                sm.pruned_nodes += 1
                break
        return best, best_action

    score, action = recurse(state, depth, float("-inf"), float("inf"), True)
    return score, action, sm.expanded_nodes, sm.pruned_nodes


with open("scenario_cards.json", encoding="utf-8") as fh:
    cards = json.load(fh)

print(f"scenarios: {len(cards)}   depth: {DEPTH}\n")

rows = []
for idx, card in enumerate(cards):
    sid = card.get("id", f"S{idx + 1}")
    state = create_initial_state(card)

    bad_score, bad_action, bad_nodes, _ = search_with_metrics(state, DEPTH, heuristic_bad, False)
    fix_score, fix_action, fix_nodes, _ = search_with_metrics(state, DEPTH, heuristic_fixed, False)
    ord_score, ord_action, ord_nodes, pruned = search_with_metrics(state, DEPTH, heuristic_fixed, True)

    rows.append({
        "Scenario": sid,
        "StartRisk": card.get("risk_score", ""),
        "HBadDecision": bad_action,
        "HFixedDecision": fix_action,
        "DecisionDiffers": bad_action != fix_action,
        "NodesUnordered": fix_nodes,
        "NodesOrdered": ord_nodes,
        "NodesPruned": pruned,
        "OrderedAgreesWithUnordered": ord_action == fix_action,
    })
    print(f"{sid}: H_bad={bad_action}  H_fixed={fix_action}  nodes {fix_nodes} -> {ord_nodes}")

df = pd.DataFrame(rows)
df.to_csv("results_reproduced.csv", index=False, encoding="utf-8")

print("\n" + df.to_string(index=False))

same = int((df["HBadDecision"] == df["HFixedDecision"]).sum())
agree = int(df["OrderedAgreesWithUnordered"].sum())
print(f"\nsame decision under both heuristics: {same}/{len(df)}")
print(f"move ordering picked the same action: {agree}/{len(df)}")
total_u = int(df["NodesUnordered"].sum())
total_o = int(df["NodesOrdered"].sum())
if total_o:
    print(f"nodes: {total_u} -> {total_o}  ({total_u / total_o:.1f}x fewer)")
print("\nwritten: results_reproduced.csv")
