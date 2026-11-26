# Corrected minimax / alpha-beta implementation.
#
# Fixes over the raw LLM version:
#   E7  utility/heuristic confusion -> is_terminal and depth == 0 are separate branches
#   E8  sabotaged heuristic accepted -> verification-aware heuristic_fixed
#   E10 no move ordering             -> order_moves() before recursing
#
# Self-contained and runnable:
#     python fixed_solution.py
#
# Runs all 10 scenarios through the sabotaged heuristic (Model C), the corrected
# heuristic (Model D) and corrected + move ordering (Model E), then writes
# results.csv and two figures. The numbers this produces are the ones in the
# README table.
#
# Expects attacker_actions.csv, defender_actions.csv and scenario_cards.json in
# the working directory. They are in ../results/ and are copied across if needed.

import json
import os
import shutil
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.join(HERE, "..", "results")
for name in ("attacker_actions.csv", "defender_actions.csv", "scenario_cards.json"):
    src = os.path.join(RESULTS, name)
    if os.path.exists(src):
        shutil.copy(src, name)

import starter_minimax as sm
from starter_minimax import (
    alphabeta,
    alphabeta_ordered,
    apply_action,
    create_initial_state,
    heuristic_bad,
    heuristic_fixed,
    order_moves,
)

# Four plies ahead: two defender moves and two attacker moves.
SEARCH_DEPTH = 4

with open("scenario_cards.json", encoding="utf-8") as fh:
    scenarios = json.load(fh)

print("running {} scenarios at depth {}\n".format(len(scenarios), SEARCH_DEPTH))

# Scenario S10 uses -1 as "randomise these values", so its numbers change on
# every run. The seed makes the run reproducible: same seed, same table.
#
# Each model gets a fresh initial state, the same way the original run did, so
# the RNG advances between models. With this seed the output matches the
# published table cell for cell, including the randomised scenario.
RANDOM_SEED = 5

results = []
for scenario in scenarios:
    sid = scenario["id"]
    sm.random.seed(RANDOM_SEED)

    # Model C: sabotaged heuristic, plain alpha-beta.
    state = create_initial_state(scenario)
    sm.expanded_nodes = 0
    sm.pruned_nodes = 0
    best_bad, action_bad = float("-inf"), None
    for action in sm.defender_df.index:
        child = apply_action(state, action, "MAX")
        val = alphabeta(child, SEARCH_DEPTH - 1, float("-inf"), float("inf"), False, heuristic_bad)
        if val > best_bad:
            best_bad, action_bad = val, action

    # Model D: corrected heuristic, plain alpha-beta.
    state = create_initial_state(scenario)
    sm.expanded_nodes = 0
    sm.pruned_nodes = 0
    best_fixed, action_fixed = float("-inf"), None
    for action in sm.defender_df.index:
        child = apply_action(state, action, "MAX")
        val = alphabeta(child, SEARCH_DEPTH - 1, float("-inf"), float("inf"), False, heuristic_fixed)
        if val > best_fixed:
            best_fixed, action_fixed = val, action
    nodes_d = sm.expanded_nodes

    # Model E: corrected heuristic plus move ordering.
    state = create_initial_state(scenario)
    sm.expanded_nodes = 0
    sm.pruned_nodes = 0
    started = time.time()
    best_ord = float("-inf")
    for action in order_moves(state, sm.defender_df.index, "MAX", heuristic_fixed):
        child = apply_action(state, action, "MAX")
        val = alphabeta_ordered(child, SEARCH_DEPTH - 1, float("-inf"), float("inf"), False, heuristic_fixed)
        if val > best_ord:
            best_ord = val
    elapsed = round((time.time() - started) * 1000, 2)
    nodes_e, pruned_e = sm.expanded_nodes, sm.pruned_nodes

    gap = best_fixed - best_bad

    results.append({
        "Scenario": sid,
        "StartRisk": scenario["risk_score"],
        "HBadDecision": action_bad,
        "HFixedDecision": action_fixed,
        "HeuristicGap": gap,
        "NodesModelD": nodes_d,
        "NodesModelE": nodes_e,
        "PrunedModelE": pruned_e,
        "TimeModelEms": elapsed,
    })
    print("{}: H_bad={}  H_fixed={}  gap={}  nodes {} -> {}".format(
        sid, action_bad, action_fixed, gap, nodes_d, nodes_e))

df = pd.DataFrame(results)
df.to_csv("results.csv", index=False, encoding="utf-8")
print("\n" + df.to_string(index=False))

# Figure 1: node reduction from move ordering.
plt.figure(figsize=(10, 5))
x = range(len(df))
plt.bar([i - 0.2 for i in x], df["NodesModelD"], width=0.4, label="Model D (no ordering)")
plt.bar([i + 0.2 for i in x], df["NodesModelE"], width=0.4, label="Model E (ordered)")
plt.xticks(list(x), df["Scenario"])
plt.title("Nodes expanded: move ordering effect")
plt.xlabel("Scenario")
plt.ylabel("Nodes expanded")
plt.legend()
plt.grid(axis="y", linestyle="--", alpha=0.6)
plt.tight_layout()
plt.savefig("figures/move_ordering_etkisi.png", dpi=150)

# Figure 2: heuristic comparison.
plt.figure(figsize=(10, 5))
plt.bar(df["Scenario"], df["HeuristicGap"], color="steelblue", edgecolor="black")
plt.title("Decision value gap: corrected vs sabotaged heuristic")
plt.xlabel("Scenario")
plt.ylabel("H_fixed value - H_bad value")
plt.grid(axis="y", linestyle="--", alpha=0.6)
plt.tight_layout()
plt.savefig("figures/heuristik_farki.png", dpi=150)

same = int((df["HBadDecision"] == df["HFixedDecision"]).sum())
print("\nsame decision under both heuristics: {}/{}".format(same, len(df)))
print("nodes: {} -> {}  ({:.1f}x fewer)".format(
    int(df["NodesModelD"].sum()), int(df["NodesModelE"].sum()),
    df["NodesModelD"].sum() / max(1, df["NodesModelE"].sum())))
print("\nwritten: results.csv and figures/")
