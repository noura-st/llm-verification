# Corrected implementation of the dynamic A* model.
#
# Fixes over the raw LLM version:
#   E3  static heuristic        -> alarm-dependent heuristic
#   E5  state was `node`        -> state is (node, step, alarm_bin)
#   E8  sub-optimal paths       -> consequence of the two above
#   E10 missing quarantine rule -> +10 penalty on critical nodes under high alarm
#
# This file is self-contained and runnable:
#     python fixed_code.py
#
# It generates the synthetic network topologies, runs all 12 scenarios through
# the static baseline and the corrected model, and writes results.csv plus the
# three figures.

import heapq
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

os.makedirs("figures", exist_ok=True)

PARAMS = {
    "alpha": 0.60,
    "beta": 0.20,
    "gamma": 0.15,
    "delta": 0.10,
    "lambda": 1.5,
    "eta": 0.8,
    "zone_sensitivity": {
        "UserNet": 0.20,
        "AcademicNet": 0.30,
        "AdminNet": 0.50,
        "FinanceNet": 0.70,
        "ServerNet": 0.80,
        "AuthNet": 0.90,
        "CoreNet": 1.00,
    },
}


def discretize_alarm(current_alarm):
    """E5: the alarm is part of the state, so it has to be discretised."""
    if current_alarm <= 0.20:
        return 0
    if current_alarm <= 0.40:
        return 1
    if current_alarm <= 0.60:
        return 2
    if current_alarm <= 0.80:
        return 3
    return 4


def calculate_node_risk(node_data):
    crit = (node_data["criticality"] - 1) / 4.0
    priv = (node_data["privilege"] - 1) / 4.0
    return 0.4 * crit + 0.3 * priv + 0.3 * node_data["ids_coverage"]


def update_alarm(current_alarm, node_risk, monitored_edge, segment_jump, params, noise=0.0):
    a, b, g, d = params["alpha"], params["beta"], params["gamma"], params["delta"]
    new_alarm = a * current_alarm + b * node_risk + g * monitored_edge + d * segment_jump + noise
    return min(1.0, max(0.0, new_alarm))


def dynamic_edge_cost(edge_data, target_node_data, current_alarm, params):
    """E10: quarantine penalty when the alarm is high and the node is critical."""
    base = edge_data["base_cost"]
    lam = params["lambda"]
    ids_cov = target_node_data["ids_coverage"]
    quarantine = 10.0 if (current_alarm > 0.75 and target_node_data["criticality"] >= 4) else 0.0
    return base * (1.0 + lam * current_alarm * ids_cov) + quarantine


def dynamic_heuristic(node_data, current_alarm, params):
    """E3: the heuristic rises with the alarm instead of being constant."""
    zone = params["zone_sensitivity"].get(node_data["segment"], 0.5)
    h_static = node_data["min_hop"] * 2.0
    return h_static * (1.0 + params["eta"] * current_alarm * zone)


def generate_network(num_nodes, seed=42):
    rng = np.random.RandomState(seed)
    segments = list(PARAMS["zone_sensitivity"].keys())

    nodes = {}
    for i in range(1, num_nodes + 1):
        name = "N{:02d}".format(i)
        nodes[name] = {
            "criticality": int(rng.randint(1, 6)),
            "privilege": int(rng.randint(1, 6)),
            "ids_coverage": float(np.round(rng.uniform(0.1, 0.95), 2)),
            "segment": segments[(i - 1) % len(segments)],
            "min_hop": max(1, int(np.ceil((num_nodes - i) / 2.0))),
        }

    edges = {}
    names = list(nodes.keys())
    for i, u in enumerate(names):
        edges[u] = {}
        for j in range(i + 1, min(i + 4, len(names))):
            v = names[j]
            edges[u][v] = {
                "base_cost": float(np.round(rng.uniform(2.0, 8.0), 1)),
                "monitored": int(rng.choice([0, 1])),
                "segment_jump": 1 if nodes[u]["segment"] != nodes[v]["segment"] else 0,
            }
    return {"nodes": nodes, "edges": edges}


def run_static_astar(graph, start, target):
    """Baseline: fixed costs, state is just the node.

    Returns the path, not its cost. A path found under static costs has to be
    judged under the dynamic cost model, otherwise the comparison is not fair:
    static A* ignores the alarm, so of course its own arithmetic looks cheap.
    """
    open_set = [(0.0, 0.0, start, [start])]
    g_score = {start: 0.0}
    expanded = 0
    while open_set:
        _, g, u, path = heapq.heappop(open_set)
        expanded += 1
        if u == target:
            return path, expanded
        for v, edge in graph["edges"].get(u, {}).items():
            cost = g + edge["base_cost"]
            if cost < g_score.get(v, float("inf")):
                g_score[v] = cost
                heapq.heappush(open_set,
                               (cost + graph["nodes"][v]["min_hop"] * 2.0, cost, v, path + [v]))
    return [], expanded


def evaluate_path(graph, path, params, noise_level, seed=7):
    """Cost of a given path under the dynamic alarm model."""
    if not path:
        return float("inf"), 1.0
    rng = np.random.RandomState(seed)
    alarm = 0.10
    total = 0.0
    for u, v in zip(path, path[1:]):
        edge = graph["edges"][u][v]
        v_data = graph["nodes"][v]
        total += dynamic_edge_cost(edge, v_data, alarm, params)
        risk = calculate_node_risk(v_data)
        noise = rng.normal(0, noise_level) if noise_level > 0 else 0.0
        alarm = update_alarm(alarm, risk, edge["monitored"], edge["segment_jump"], params, noise)
    return total, alarm


def run_dynamic_astar(graph, start, target, params, noise_level):
    """Corrected model: state is (node, step, alarm_bin)."""
    initial_alarm = 0.10
    open_set = []
    heapq.heappush(
        open_set,
        (dynamic_heuristic(graph["nodes"][start], initial_alarm, params),
         0.0, start, 0, initial_alarm, [start]),
    )
    g_score = {(start, 0, discretize_alarm(initial_alarm)): 0.0}
    expanded = 0
    rng = np.random.RandomState(7)

    while open_set:
        _, g, u, step, alarm, path = heapq.heappop(open_set)
        expanded += 1
        if u == target:
            return g, alarm, expanded

        for v, edge in graph["edges"].get(u, {}).items():
            v_data = graph["nodes"][v]
            cost = dynamic_edge_cost(edge, v_data, alarm, params)
            risk = calculate_node_risk(v_data)
            noise = rng.normal(0, noise_level) if noise_level > 0 else 0.0
            next_alarm = update_alarm(alarm, risk, edge["monitored"], edge["segment_jump"], params, noise)
            next_state = (v, step + 1, discretize_alarm(next_alarm))

            tentative = g + cost
            if tentative < g_score.get(next_state, float("inf")):
                g_score[next_state] = tentative
                h = dynamic_heuristic(v_data, next_alarm, params)
                heapq.heappush(open_set, (tentative + h, tentative, v, step + 1,
                                          next_alarm, path + [v]))

    return float("inf"), 1.0, expanded


SCENARIOS = [
    ("S1", 20, "low", 0.01),
    ("S2", 20, "medium", 0.05),
    ("S3", 20, "high", 0.12),
    ("S4", 50, "low", 0.01),
    ("S5", 50, "medium", 0.05),
    ("S6", 50, "high", 0.12),
    ("S7", 100, "low", 0.01),
    ("S8", 100, "medium", 0.05),
    ("S9", 100, "high", 0.12),
    ("S10", 100, "very high", 0.20),
    ("S11", 150, "high", 0.12),
    ("S12", 150, "very high", 0.20),
]

rows = []
for sid, n, vol, noise in SCENARIOS:
    graph = generate_network(n, seed=100 + int(sid[1:]))
    start, target = "N01", "N{:02d}".format(n)

    static_path, static_nodes = run_static_astar(graph, start, target)
    # The static path is scored with the dynamic model: that is the comparison.
    static_cost, _ = evaluate_path(graph, static_path, PARAMS, noise)
    dyn_cost, final_alarm, dyn_nodes = run_dynamic_astar(graph, start, target, PARAMS, noise)

    gap = 0.0 if dyn_cost in (0, float("inf")) else (static_cost - dyn_cost) / dyn_cost * 100.0

    rows.append({
        "Scenario": sid,
        "Nodes": n,
        "Volatility": vol,
        "StaticCost": round(static_cost, 2),
        "DynamicCost": round(dyn_cost, 2),
        "FinalAlarm": round(final_alarm, 2),
        "NodesExpanded": dyn_nodes,
        "OptimalityGapPct": round(gap, 2),
    })
    print("{:<4} n={:<4} {:<10} static={:<8.2f} dynamic={:<8.2f} gap={:>7.2f}%  expanded={}".format(
        sid, n, vol, static_cost, dyn_cost, gap, dyn_nodes))

df = pd.DataFrame(rows)
df.to_csv("results_reproduced.csv", index=False, encoding="utf-8")

plt.figure(figsize=(10, 5))
plt.plot(df["Scenario"], df["DynamicCost"], marker="o", linewidth=2, color="red",
         label="Dynamic A* (corrected)")
plt.plot(df["Scenario"], df["StaticCost"], marker="x", linestyle="--", color="blue",
         label="Static A* (baseline)")
plt.title("Path cost by scenario")
plt.xlabel("Scenario")
plt.ylabel("Total path cost")
plt.grid(True, linestyle="--", alpha=0.6)
plt.legend()
plt.tight_layout()
plt.savefig("figures/cost_comparison.png", dpi=150)

plt.figure(figsize=(8, 5))
by_vol = df.groupby("Volatility")["OptimalityGapPct"].mean().reindex(
    ["low", "medium", "high", "very high"])
bars = plt.bar(by_vol.index, by_vol.values, color="orangered", edgecolor="black", alpha=0.85)
for bar in bars:
    y = bar.get_height()
    plt.text(bar.get_x() + bar.get_width() / 2.0, y + 0.5,
             "{:.1f}%".format(y), ha="center", va="bottom", fontweight="bold")
plt.title("Optimality gap of the static baseline, by alarm volatility")
plt.xlabel("Alarm volatility")
plt.ylabel("Gap from the corrected optimum (%)")
plt.grid(axis="y", linestyle="--", alpha=0.6)
plt.tight_layout()
plt.savefig("figures/optimality_gap.png", dpi=150)

plt.figure(figsize=(10, 5))
plt.bar(df["Scenario"], df["NodesExpanded"], color="teal", edgecolor="black", alpha=0.8)
plt.title("Nodes expanded by the corrected model")
plt.xlabel("Scenario")
plt.ylabel("Nodes expanded")
plt.grid(axis="y", linestyle="--", alpha=0.6)
plt.tight_layout()
plt.savefig("figures/node_expansion.png", dpi=150)

print("\nwritten: results_reproduced.csv and figures/")
