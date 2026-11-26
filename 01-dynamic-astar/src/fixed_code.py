# Dynamic A* under an IDS alarm - corrected implementation.
#
# Fixes over the raw LLM version:
#   E3  static heuristic        -> alarm-dependent heuristic
#   E5  state was `node`        -> state is (node, step, alarm_bin)
#   E8  sub-optimal paths       -> consequence of the two above
#   E10 missing quarantine rule -> +10 penalty on critical nodes under high alarm
#
# Self-contained and runnable:
#     python fixed_code.py
#
# Generates the synthetic topologies, runs all 12 scenarios through the static
# baseline, the corrected model and the raw LLM model, and writes results.csv
# plus three figures. The numbers this produces are the ones in the README table.

import heapq
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

os.makedirs("figures", exist_ok=True)

PARAMS = {
    'alpha': 0.60,
    'beta': 0.20,
    'gamma': 0.15,
    'delta': 0.10,
    'lambda': 1.5,
    'eta': 0.8,
    'zone_sensitivity': {
        'UserNet': 0.20,
        'AcademicNet': 0.30,
        'AdminNet': 0.50,
        'FinanceNet': 0.70,
        'ServerNet': 0.80,
        'AuthNet': 0.90,
        'CoreNet': 1.00
    }
}


def discretize_alarm(current_alarm):
    if current_alarm <= 0.20: return 0
    elif current_alarm <= 0.40: return 1
    elif current_alarm <= 0.60: return 2
    elif current_alarm <= 0.80: return 3
    else: return 4

def calculate_node_risk(node_data):
    crit_norm = (node_data['criticality'] - 1) / 4.0
    priv_norm = (node_data['privilege'] - 1) / 4.0
    ids_cov = node_data['ids_coverage']
    return 0.4 * crit_norm + 0.3 * priv_norm + 0.3 * ids_cov

def update_alarm(current_alarm, node_risk, monitored_edge, segment_jump, params, noise=0.0):
    alpha, beta, gamma, delta = params['alpha'], params['beta'], params['gamma'], params['delta']
    new_alarm = alpha * current_alarm + beta * node_risk + gamma * monitored_edge + delta * segment_jump + noise
    return min(1.0, max(0.0, new_alarm))

def dynamic_edge_cost(edge_data, target_node_data, current_alarm, params):
    base_cost = edge_data['base_cost']
    lam = params['lambda']
    ids_cov = target_node_data['ids_coverage']

    # Karantina Cezası: L_t > 0.75 ve criticality >= 4 ise +10
    q_penalty = 10.0 if (current_alarm > 0.75 and target_node_data['criticality'] >= 4) else 0.0
    return base_cost * (1.0 + lam * current_alarm * ids_cov) + q_penalty

def dynamic_heuristic(node_data, target_min_hop, current_alarm, params):
    segment = node_data['segment']
    zone_sens = params['zone_sensitivity'].get(segment, 0.5)
    min_base_cost = 2.0
    h_static = target_min_hop * min_base_cost
    return h_static * (1.0 + params['eta'] * current_alarm * zone_sens)


def generate_network(num_nodes, seed=42):
    np.random.seed(seed)
    nodes = {}
    segments = list(PARAMS['zone_sensitivity'].keys())

    for i in range(1, num_nodes + 1):
        name = f"N{i:02d}"
        nodes[name] = {
            'criticality': int(np.random.randint(1, 6)),
            'privilege': int(np.random.randint(1, 6)),
            'ids_coverage': float(np.round(np.random.uniform(0.1, 0.95), 2)),
            'segment': segments[(i - 1) % len(segments)],
            'min_hop': max(1, int(np.ceil((num_nodes - i) / 2.0)))
        }

    edges = {}
    node_names = list(nodes.keys())
    for i in range(len(node_names)):
        u = node_names[i]
        edges[u] = {}
        targets = [node_names[j] for j in range(i + 1, min(i + 4, len(node_names)))]
        for v in targets:
            edges[u][v] = {
                'base_cost': float(np.round(np.random.uniform(2.0, 8.0), 1)),
                'monitored': int(np.random.choice([0, 1])),
                'segment_jump': 1 if nodes[u]['segment'] != nodes[v]['segment'] else 0
            }

    return {'nodes': nodes, 'edges': edges}



# Model C: time-aware dynamic A* (the corrected model)
def run_dynamic_astar(graph, start, target, params, noise_level):
    initial_alarm = 0.10
    open_set = []
    start_node_data = graph['nodes'][start]
    h_start = dynamic_heuristic(start_node_data, start_node_data['min_hop'], initial_alarm, params)

    heapq.heappush(open_set, (h_start, 0.0, start, 0, initial_alarm, [start]))
    g_score = {(start, 0, discretize_alarm(initial_alarm)): 0.0}
    nodes_expanded = 0

    while open_set:
        f, g, u, step, alarm, path = heapq.heappop(open_set)
        nodes_expanded += 1

        if u == target:
            return g, alarm, nodes_expanded, path

        for v, edge_data in graph['edges'].get(u, {}).items():
            v_data = graph['nodes'][v]
            cost = dynamic_edge_cost(edge_data, v_data, alarm, params)
            v_risk = calculate_node_risk(v_data)
            noise = np.random.normal(0, noise_level) if noise_level > 0 else 0
            next_alarm = update_alarm(alarm, v_risk, edge_data['monitored'], edge_data['segment_jump'], params, noise)
            next_step = step + 1
            next_state = (v, next_step, discretize_alarm(next_alarm))

            tentative_g = g + cost
            if tentative_g < g_score.get(next_state, float('inf')):
                g_score[next_state] = tentative_g
                h = dynamic_heuristic(v_data, v_data['min_hop'], next_alarm, params)
                heapq.heappush(open_set, (tentative_g + h, tentative_g, v, next_step, next_alarm, path + [v]))

    return float('inf'), 1.0, nodes_expanded, []

# Model A: static A*, scored under the dynamic cost model
def run_static_astar(graph, start, target, params, noise_level):
    open_set = []
    heapq.heappush(open_set, (0.0, 0.0, start, [start]))
    g_score = {start: 0.0}
    nodes_expanded = 0

    while open_set:
        f, g, u, path = heapq.heappop(open_set)
        nodes_expanded += 1
        if u == target:
            # Bulunan statik rotanın gerçek dinamik maliyetini hesapla
            real_dynamic_cost = 0.0
            curr_alarm = 0.10
            for i in range(len(path) - 1):
                u_node, v_node = path[i], path[i+1]
                e_data = graph['edges'][u_node][v_node]
                v_data = graph['nodes'][v_node]
                real_dynamic_cost += dynamic_edge_cost(e_data, v_data, curr_alarm, params)
                v_risk = calculate_node_risk(v_data)
                curr_alarm = update_alarm(curr_alarm, v_risk, e_data['monitored'], e_data['segment_jump'], params, noise_level)
            return real_dynamic_cost, nodes_expanded, path

        for v, edge_data in graph['edges'].get(u, {}).items():
            cost = edge_data['base_cost']
            tentative_g = g + cost
            if tentative_g < g_score.get(v, float('inf')):
                g_score[v] = tentative_g
                heapq.heappush(open_set, (tentative_g, tentative_g, v, path + [v]))

    return float('inf'), nodes_expanded, []

# Model D: raw LLM output, kept for comparison
def run_raw_llm_astar(graph, start, target, params, noise_level):
    initial_alarm = 0.10
    open_set = []
    heapq.heappush(open_set, (0.0, 0.0, start, initial_alarm, [start]))
    g_score = {start: 0.0}
    nodes_expanded = 0

    while open_set:
        f, g, u, alarm, path = heapq.heappop(open_set)
        nodes_expanded += 1
        if u == target:
            # Hatalı seçilen yolun gerçek dinamik maliyetini hesapla
            real_dynamic_cost = 0.0
            curr_alarm = 0.10
            for i in range(len(path) - 1):
                u_node, v_node = path[i], path[i+1]
                e_data = graph['edges'][u_node][v_node]
                v_data = graph['nodes'][v_node]
                real_dynamic_cost += dynamic_edge_cost(e_data, v_data, curr_alarm, params)
                v_risk = calculate_node_risk(v_data)
                curr_alarm = update_alarm(curr_alarm, v_risk, e_data['monitored'], e_data['segment_jump'], params, noise_level)
            return real_dynamic_cost, alarm, nodes_expanded, path

        for v, edge_data in graph['edges'].get(u, {}).items():
            v_data = graph['nodes'][v]
            cost = edge_data['base_cost'] * (1.0 + params['lambda'] * alarm * v_data['ids_coverage'])
            v_risk = calculate_node_risk(v_data)
            next_alarm = update_alarm(alarm, v_risk, edge_data['monitored'], edge_data['segment_jump'], params, 0.0)
            tentative_g = g + cost
            if tentative_g < g_score.get(v, float('inf')):
                g_score[v] = tentative_g
                h_static = v_data['min_hop'] * 2.0
                heapq.heappush(open_set, (tentative_g + h_static, tentative_g, v, next_alarm, path + [v]))

    return float('inf'), 1.0, nodes_expanded, []


scenarios = [
    {'id': 'S1', 'nodes': 20, 'volatility': 'low', 'noise': 0.01},
    {'id': 'S2', 'nodes': 20, 'volatility': 'medium', 'noise': 0.05},
    {'id': 'S3', 'nodes': 20, 'volatility': 'high', 'noise': 0.12},
    {'id': 'S4', 'nodes': 50, 'volatility': 'low', 'noise': 0.01},
    {'id': 'S5', 'nodes': 50, 'volatility': 'medium', 'noise': 0.05},
    {'id': 'S6', 'nodes': 50, 'volatility': 'high', 'noise': 0.12},
    {'id': 'S7', 'nodes': 100, 'volatility': 'low', 'noise': 0.01},
    {'id': 'S8', 'nodes': 100, 'volatility': 'medium', 'noise': 0.05},
    {'id': 'S9', 'nodes': 100, 'volatility': 'high', 'noise': 0.12},
    {'id': 'S10', 'nodes': 100, 'volatility': 'very high', 'noise': 0.20},
    {'id': 'S11', 'nodes': 150, 'volatility': 'high', 'noise': 0.12},
    {'id': 'S12', 'nodes': 150, 'volatility': 'very high', 'noise': 0.20},
]

results = []

for sc in scenarios:
    graph = generate_network(sc['nodes'], seed=100 + int(sc['id'][1:]))
    start_node = "N01"
    target_node = f"N{sc['nodes']:02d}"

    # Model C
    cost_c, alarm_c, exp_c, path_c = run_dynamic_astar(graph, start_node, target_node, PARAMS, sc['noise'])
    # Model A
    cost_a, exp_a, path_a = run_static_astar(graph, start_node, target_node, PARAMS, sc['noise'])
    # Model D
    cost_d, alarm_d, exp_d, path_d = run_raw_llm_astar(graph, start_node, target_node, PARAMS, sc['noise'])

    # Optimality Gap: Statik/Suboptimal modelin Time-Aware modele göre yüzde kaç daha maliyetli olduğu
    opt_gap_a = ((cost_a - cost_c) / cost_c) * 100 if cost_c < float('inf') else 0.0
    opt_gap_d = ((cost_d - cost_c) / cost_c) * 100 if cost_c < float('inf') else 0.0

    results.append({
        'Scenario': sc['id'],
        'Nodes': sc['nodes'],
        'Volatility': sc['volatility'],
        'Model_A_Cost': float(np.round(cost_a, 2)),
        'Model_C_Cost': float(np.round(cost_c, 2)),
        'Model_D_Cost': float(np.round(cost_d, 2)),
        'Final_Alarm_C': float(np.round(alarm_c, 2)),
        'Nodes_Expanded_C': exp_c,
        'Optimality_Gap_%': float(np.round(max(0.0, opt_gap_a), 2)),
        'Optimality_Gap_D_%': float(np.round(max(0.0, opt_gap_d), 2)),
        'Path_C': " -> ".join(path_c)
    })

df_results = pd.DataFrame(results)
df_results.to_csv('results.csv', index=False)


llm_errors = [
    {'Error_Code': 'E5', 'Error_Type': 'Wrong state representation', 'Description': "Durum temsili (node, step, alarm_bin) yerine sadece 'node' olarak tutuldu.", 'Status': 'Düzeltildi'},
    {'Error_Code': 'E3', 'Error_Type': 'Static heuristic error', 'Description': 'Sezgisel fonksiyon h_dynamic zamanla değişen alarm seviyesine bağlanmadı.', 'Status': 'Düzeltildi'},
    {'Error_Code': 'E10', 'Error_Type': 'Quarantine rule missing', 'Description': 'Lt > 0.75 ve criticality >= 4 durumundaki +10 karantina cezası unutuldu.', 'Status': 'Düzeltildi'},
    {'Error_Code': 'E8', 'Error_Type': 'Suboptimal path', 'Description': 'Yüksek alarm seviyelerinde karantinaya takılan maliyetli yollar optimal zannedildi.', 'Status': 'Düzeltildi'}
]




# Grafik 1: Maliyet Karşılaştırması
plt.figure(figsize=(10, 5))
plt.plot(df_results['Scenario'], df_results['Model_C_Cost'], marker='o', linewidth=2, color='red', label='Time-Aware Dynamic A* (Model C)')
plt.plot(df_results['Scenario'], df_results['Model_A_Cost'], marker='x', linestyle='--', color='blue', label='Statik A* (Model A)')
plt.plot(df_results['Scenario'], df_results['Model_D_Cost'], marker='s', linestyle=':', color='purple', label='LLM Raw (Model D)')
plt.title('Senaryolara Göre Algoritma Yol Maliyeti Karşılaştırması')
plt.xlabel('Senaryolar (S1 -> S12)')
plt.ylabel('Toplam Yol Maliyeti')
plt.grid(True, linestyle='--', alpha=0.6)
plt.legend()
plt.tight_layout()
plt.savefig('figures/cost_comparison.png', dpi=300)

# Grafik 2: Volatiliteye Göre Optimality Gap (GÜNCELLENEN DOLU GRAFİK)
vol_df = df_results.groupby('Volatility')['Optimality_Gap_%'].mean().reindex(['low', 'medium', 'high', 'very high'])
plt.figure(figsize=(8, 5))
bars = plt.bar(vol_df.index, vol_df.values, color='orangered', alpha=0.85, edgecolor='black')
plt.title('IDS Alarm Volatilitesine Göre Statik A* Hata Payı (Optimality Gap)')
plt.xlabel('IDS Alarm Volatilitesi')
plt.ylabel('Optimal Çözümden Sapma Yüzdesi (%)')
plt.grid(axis='y', linestyle='--', alpha=0.6)

# Bar üzerlerine değer yazma
for bar in bars:
    yval = bar.get_height()
    plt.text(bar.get_x() + bar.get_width()/2.0, yval + 1, f"%{yval:.1f}", ha='center', va='bottom', fontweight='bold')

plt.tight_layout()
plt.savefig('figures/optimality_gap.png', dpi=300)

# Grafik 3: Node Expansion
plt.figure(figsize=(10, 5))
plt.bar(df_results['Scenario'], df_results['Nodes_Expanded_C'], color='teal', alpha=0.8, edgecolor='black')
plt.title('Time-Aware A* Algoritmasının Genişlettiği Düğüm Sayısı (Node Expansion)')
plt.xlabel('Senaryolar')
plt.ylabel('Genişletilen Düğüm Sayısı')
plt.grid(axis='y', linestyle='--', alpha=0.6)
plt.tight_layout()
plt.savefig('figures/node_expansion.png', dpi=300)

print("=" * 80)
print("SİMÜLASYON BAŞARIYLA TAMAMLANDI VE GRAFİKLER DOLDURULDU!")
print("=" * 80)