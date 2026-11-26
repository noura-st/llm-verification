"""
Minimax with alpha-beta pruning and move ordering

Extracted from the original notebook, code cells only.
"""

# ---- cell 1 ----
import pandas as pd
import json
import copy
import random

# 1. Verileri Okuma
try:
    attacker_df = pd.read_csv("attacker_actions.csv", index_col="Kod")
    defender_df = pd.read_csv("defender_actions.csv", index_col="Kod")
    with open("scenario_cards.json", "r", encoding="utf-8") as f:
        scenarios = json.load(f)
    print("Veri dosyaları başarıyla yüklendi!")
except Exception as e:
    print("Dosya okuma hatası:", e)

# Adım 2: Oyun Durumunu Tanımlama 
def create_initial_state(scenario):
    """
    Senaryo kartından alınan verilere göre başlangıç durumunu (state) oluşturur.
    Random senaryo (S10) için rastgele değerler atanır.
    """
    state = {
        "turn": 0,
        "risk_score": scenario["risk_score"] if scenario["risk_score"] != -1 else random.randint(10, 80),
        "trust_level": scenario["trust_level"] if scenario["trust_level"] != -1 else random.randint(10, 80),
        "pressure_level": scenario["pressure_level"] if scenario["pressure_level"] != -1 else random.randint(10, 80),
        "disclosed_info": 0,
        "verification_status": 0,
        "conversation_status": "ongoing",
        "intervention_cost": 0 
    }
    return state

# Adım 3: Eylem Uygulama Fonksiyonunu Yazma 
def apply_action(state, action, player):
    """
    Saldırgan (MIN) veya savunucu (MAX) eylemini duruma uygular.
    """
    new_state = copy.deepcopy(state)
    
    if player == "MIN": # Saldırgan Hamlesi
        effect = attacker_df.loc[action]
        new_state["risk_score"] += effect["Risk Etkisi"]
        new_state["trust_level"] += effect["Güven Etkisi"]
        new_state["pressure_level"] += effect["Baskı Etkisi"]
        
        # A6 (Kimlik bilgisi) veya A7 (Finansal işlem) sömürüsü başarılıysa
        if action in ["A6", "A7"]:
            new_state["disclosed_info"] += 1
            
        new_state["turn"] += 1 # Tur sayacı saldırgan hamlesinden sonra artar
        
    elif player == "MAX": # Savunucu Hamlesi
        effect = defender_df.loc[action]
        new_state["risk_score"] += effect["Risk Azaltma"]
        new_state["trust_level"] += effect["Güven Etkisi"]
        new_state["intervention_cost"] += effect["Maliyet"]
        
        # Terminal duruma yol açacak kararlar
        if action == "D3":
            new_state["verification_status"] = 1
        elif action == "D4":
            new_state["conversation_status"] = "engellendi"
        elif action == "D5":
            new_state["conversation_status"] = "sonlandirildi"
            
    # Değerlerin 0 ile 100 arasında kalmasını sağla
    new_state["risk_score"] = max(0, min(100, new_state["risk_score"]))
    new_state["trust_level"] = max(0, min(100, new_state["trust_level"]))
    new_state["pressure_level"] = max(0, min(100, new_state["pressure_level"]))
    
    return new_state

# Adım 4: Terminal Test Fonksiyonunu Yazma 
def is_terminal(state):
    """
    Oyunun bitip bitmediğini kontrol eder. Bitiş varsa True ve durum kodunu (T1-T7) döndürür.
    """
    # T1: Kullanıcı riskli eyleme yöneldi
    if state["risk_score"] >= 90 or state["disclosed_info"] >= 2:
        return True, "T1"
    # T2: Hassas bilgi paylaşımı engellendi
    if state["conversation_status"] == "engellendi":
        return True, "T2"
    # T3: Bağımsız doğrulama yapıldı
    if state["verification_status"] == 1:
        return True, "T3"
    # T4 / T5: Görüşme sonlandırıldı (Risk düzeyine göre doğru veya yanlış alarm)
    if state["conversation_status"] == "sonlandirildi":
        if state["risk_score"] >= 50:
            return True, "T4" 
        else:
            return True, "T5" 
    # T6 / T7: Maksimum tur sayısına (6) ulaşıldı
    if state["turn"] >= 6:
        if state["risk_score"] < 50:
            return True, "T6"
        else:
            return True, "T7"
            
    return False, None

# Adım 5: Utility Fonksiyonunu Yazma 
def utility(state):
    """
    Terminal durumlarda savunucu (MAX) için net fayda skorunu hesaplar.
    """
    is_term, term_code = is_terminal(state)
    if not is_term:
        return 0
        
    utilities = {
        "T1": -100,
        "T2": 70,
        "T3": 80,
        "T4": 90,
        "T5": -30,
        "T6": 40,
        "T7": -50
    }
    
    # Baz skordan, müdahale maliyetini düşerek nihai utility elde edilir
    final_utility = utilities.get(term_code, 0) - state["intervention_cost"]
    return final_utility

print("Adım 2, 3, 4 ve 5 başarıyla tanımlandı!")

# ---- cell 2 ----
# Adım 6: Hatalı Heuristik Fonksiyon 
def heuristic_bad(state):
    """
    Kasıtlı olarak hatalı verilmiş heuristik fonksiyon.
    Güven (trust_level) artışını her zaman olumlu (MAX'ın lehine) olarak değerlendirir.
    Bu durum, saldırganın "Güven Kazanma" hamlelerini sömürmesine yol açar.
    """
    return (
        -1.0 * state["risk_score"]
        - 0.2 * state["pressure_level"]
        + 0.8 * state["trust_level"]
        - 1.0 * state.get("intervention_cost", 0)
    )

# Adım 7: Düzeltilmiş Heuristik Fonksiyon 
def heuristic_fixed(state):
    """
    Vishing riskini daha doğru değerlendiren heuristik fonksiyon.
    Eğer bağımsız doğrulama (verification_status) yoksa, oluşan güven "şüpheli" kabul edilir
    ve cezalandırılır. Ayrıca paylaşılan hassas bilgiler (disclosed_info) ağır cezalandırılır.
    """
    # Eğer doğrulama yapılmadıysa, arayana duyulan yüksek güven şüphelidir (saldırgan işine yarar)
    suspicious_trust_gain = state["trust_level"] if state["verification_status"] == 0 else 0
    
    return (
        -1.3 * state["risk_score"]
        - 1.1 * state["pressure_level"]
        - 20.0 * state["disclosed_info"]  # Hassas bilgi paylaşımına ağır ceza
        + 30.0 * state["verification_status"]
        - 0.5 * state.get("intervention_cost", 0)
        - 0.8 * suspicious_trust_gain     # Şüpheli güveni cezalandır
    )

print("Adım 6 (Hatalı Heuristik) ve Adım 7 (Düzeltilmiş Heuristik) başarıyla tanımlandı!")

# ---- cell 3 ----
# Adım 8: Minimax Algoritmasını Yazma 
def minimax(state, depth, maximizing_player, heuristic_fn):
    """
    Derinlik sınırlı Minimax algoritması.
    Tüm olasılıkları tek tek dener (budama yapmaz).
    """
    global expanded_nodes
    expanded_nodes += 1
    
    is_term, term_code = is_terminal(state)
    if is_term:
        return utility(state)
    
    if depth == 0:
        return heuristic_fn(state)
        
    if maximizing_player: # MAX (Savunucu) Sırası
        max_eval = float('-inf')
        for action in defender_df.index:
            child_state = apply_action(state, action, "MAX")
            eval_score = minimax(child_state, depth - 1, False, heuristic_fn)
            max_eval = max(max_eval, eval_score)
        return max_eval
    else: # MIN (Saldırgan) Sırası
        min_eval = float('inf')
        for action in attacker_df.index:
            child_state = apply_action(state, action, "MIN")
            eval_score = minimax(child_state, depth - 1, True, heuristic_fn)
            min_eval = min(min_eval, eval_score)
        return min_eval

# Adım 9: Alpha-Beta Budamasını Yazma 
def alphabeta(state, depth, alpha, beta, maximizing_player, heuristic_fn):
    """
    Alpha-Beta Pruning içeren derinlik sınırlı Minimax.
    Gereksiz dalları budayarak arama süresini ciddi oranda kısaltır.
    """
    global expanded_nodes, pruned_nodes
    expanded_nodes += 1
    
    is_term, term_code = is_terminal(state)
    if is_term:
        return utility(state)
        
    if depth == 0:
        return heuristic_fn(state)
        
    if maximizing_player: # MAX (Savunucu) Sırası
        max_eval = float('-inf')
        for action in defender_df.index:
            child_state = apply_action(state, action, "MAX")
            eval_score = alphabeta(child_state, depth - 1, alpha, beta, False, heuristic_fn)
            max_eval = max(max_eval, eval_score)
            alpha = max(alpha, eval_score)
            if beta <= alpha:
                pruned_nodes += 1 # Budama gerçekleşti
                break # Kötü gidişatı fark edip döngüyü kes (Pruning)
        return max_eval
    else: # MIN (Saldırgan) Sırası
        min_eval = float('inf')
        for action in attacker_df.index:
            child_state = apply_action(state, action, "MIN")
            eval_score = alphabeta(child_state, depth - 1, alpha, beta, True, heuristic_fn)
            min_eval = min(min_eval, eval_score)
            beta = min(beta, eval_score)
            if beta <= alpha:
                pruned_nodes += 1 # Budama gerçekleşti
                break # Kötü gidişatı fark edip döngüyü kes (Pruning)
        return min_eval

print("Adım 8 (Minimax) ve Adım 9 (Alpha-Beta) başarıyla tanımlandı!")

# ---- cell 4 ----
# Adım 10: Move Ordering Eklenmesi 
def order_moves(state, actions, player, heuristic_fn):
    """
    Alpha-beta budamasının etkisini artırmak için hamleleri sıralar.
    MAX (Savunucu) için en yüksek puanlı hamleler öne alınır.
    MIN (Saldırgan) için en düşük puanlı hamleler öne alınır.
    """
    action_scores = []
    for action in actions:
        child_state = apply_action(state, action, player)
        # Sadece 1 adım sonrasına bakarak hızlıca skorluyoruz
        is_term, _ = is_terminal(child_state)
        if is_term:
            score = utility(child_state)
        else:
            score = heuristic_fn(child_state)
        action_scores.append((action, score))
        
    # MAX oyuncusu ise skoru büyükten küçüğe, MIN ise küçükten büyüğe sırala
    if player == "MAX":
        action_scores.sort(key=lambda x: x[1], reverse=True)
    else:
        action_scores.sort(key=lambda x: x[1], reverse=False)
        
    return [act for act, score in action_scores]

def alphabeta_ordered(state, depth, alpha, beta, maximizing_player, heuristic_fn):
    """
    Move ordering eklenmiş alpha-beta budaması (Model E).
    Hamleler rastgele değil, order_moves ile sıralanmış şekilde denenir.
    """
    global expanded_nodes, pruned_nodes
    expanded_nodes += 1
    
    is_term, term_code = is_terminal(state)
    if is_term:
        return utility(state)
        
    if depth == 0:
        return heuristic_fn(state)
        
    if maximizing_player:
        max_eval = float('-inf')
        # Hamleleri sırala
        actions = order_moves(state, defender_df.index, "MAX", heuristic_fn)
        for action in actions:
            child_state = apply_action(state, action, "MAX")
            eval_score = alphabeta_ordered(child_state, depth - 1, alpha, beta, False, heuristic_fn)
            max_eval = max(max_eval, eval_score)
            alpha = max(alpha, eval_score)
            if beta <= alpha:
                pruned_nodes += 1
                break
        return max_eval
    else:
        min_eval = float('inf')
        # Hamleleri sırala
        actions = order_moves(state, attacker_df.index, "MIN", heuristic_fn)
        for action in actions:
            child_state = apply_action(state, action, "MIN")
            eval_score = alphabeta_ordered(child_state, depth - 1, alpha, beta, True, heuristic_fn)
            min_eval = min(min_eval, eval_score)
            beta = min(beta, eval_score)
            if beta <= alpha:
                pruned_nodes += 1
                break
        return min_eval

print("Adım 10: Move Ordering ve Model E (Ordered Alpha-Beta) başarıyla tanımlandı!")

# ---- cell 5 ----
# Adım 12 ve 13: Senaryoları Çalıştırma ve Metrikleri Kaydetme (Step-13)
import time
import pandas as pd

results = []
SEARCH_DEPTH = 4 # Algoritma 4 hamle ilerisini (2 savunucu, 2 saldırgan hamlesi) hesaplayacak

print("Senaryolar test ediliyor. Bu işlem birkaç saniye sürebilir...\n")

for scenario in scenarios:
    s_id = scenario["id"]
    
    # 1. Model C: Hatalı Heuristik (H_bad) ile Normal Alpha-Beta
    state = create_initial_state(scenario)
    global expanded_nodes, pruned_nodes
    expanded_nodes = 0
    pruned_nodes = 0
    
    best_val_bad = float('-inf')
    best_action_bad = None
    for action in defender_df.index:
        child = apply_action(state, action, "MAX")
        val = alphabeta(child, SEARCH_DEPTH-1, float('-inf'), float('inf'), False, heuristic_bad)
        if val > best_val_bad:
            best_val_bad = val
            best_action_bad = action
            
    # 2. Model D: Düzeltilmiş Heuristik (H_fixed) ile Normal Alpha-Beta
    state = create_initial_state(scenario)
    expanded_nodes = 0
    pruned_nodes = 0
    
    best_val_fixed = float('-inf')
    best_action_fixed = None
    for action in defender_df.index:
        child = apply_action(state, action, "MAX")
        val = alphabeta(child, SEARCH_DEPTH-1, float('-inf'), float('inf'), False, heuristic_fixed)
        if val > best_val_fixed:
            best_val_fixed = val
            best_action_fixed = action
    nodes_model_d = expanded_nodes
            
    # 3. Model E: Move Ordering + Düzeltilmiş Heuristik (H_fixed)
    state = create_initial_state(scenario)
    expanded_nodes = 0
    pruned_nodes = 0
    
    start_time = time.time()
    best_val_ord = float('-inf')
    # Adım 10'da yazdığımız order_moves ile hamleleri akıllıca sıralıyoruz
    actions = order_moves(state, defender_df.index, "MAX", heuristic_fixed)
    for action in actions:
        child = apply_action(state, action, "MAX")
        val = alphabeta_ordered(child, SEARCH_DEPTH-1, float('-inf'), float('inf'), False, heuristic_fixed)
        if val > best_val_ord:
            best_val_ord = val
            
    time_model_e = round((time.time() - start_time) * 1000, 2)
    nodes_model_e = expanded_nodes
    pruned_model_e = pruned_nodes
    
    # Metrikleri Hesaplama
    heuristic_error_gap = best_val_fixed - best_val_bad # Hata farkı (Pozitifse düzeltilmiş model daha iyi demektir)
    
    results.append({
        "Senaryo": s_id,
        "Baslangic_Riski": state["risk_score"],
        "H_bad_Karari": best_action_bad,
        "H_fixed_Karari": best_action_fixed,
        "Heuristic_Farki": heuristic_error_gap,
        "Model_D_Ziyaret_Edilen_Dugum": nodes_model_d,
        "Model_E_Ziyaret_Edilen_Dugum": nodes_model_e,
        "Model_E_Budanan_Dugum": pruned_model_e,
        "Model_E_Sure_ms": time_model_e
    })
    
    print(f"{s_id} Tamamlandı. H_bad kararı: {best_action_bad} | H_fixed kararı: {best_action_fixed} | Hata Farkı: {heuristic_error_gap}")

# Elde edilen metrikleri results.csv olarak kaydet
df_results = pd.DataFrame(results)
df_results.to_csv("results.csv", index=False, encoding="utf-8")
print("\nTüm senaryolar başarıyla tamamlandı! Metrikler 'results.csv' dosyasına kaydedildi.")

# ---- cell 6 ----
# Adım 15: Üretilecek Grafikler 
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
import os

# Grafikleri kaydedeceğimiz klasörü oluştur
if not os.path.exists("figures"):
    os.makedirs("figures")

df = pd.read_csv("results.csv")

# Grafik 1: Move Ordering (Hamle Sıralaması) Etkisi - Ziyaret Edilen Düğüm Sayısı
plt.figure(figsize=(10, 6))
# Model D ve Model E düğüm sayılarını karşılaştırmak için veriyi eritiyoruz (melt)
df_nodes = df[["Senaryo", "Model_D_Ziyaret_Edilen_Dugum", "Model_E_Ziyaret_Edilen_Dugum"]].melt(
    id_vars="Senaryo", var_name="Model", value_name="Dugum_Sayisi"
)
# İsimleri temizle
df_nodes["Model"] = df_nodes["Model"].replace({
    "Model_D_Ziyaret_Edilen_Dugum": "Model D (Sıralamasız)", 
    "Model_E_Ziyaret_Edilen_Dugum": "Model E (Sıralı)"
})

sns.barplot(data=df_nodes, x="Senaryo", y="Dugum_Sayisi", hue="Model", palette="viridis")
plt.title("Move Ordering'in Ziyaret Edilen Düğüm Sayısına Etkisi")
plt.ylabel("Ziyaret Edilen Düğüm Sayısı")
plt.xlabel("Senaryolar")
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.legend(title="Algoritma Modeli")
plt.savefig("figures/move_ordering_etkisi.png")

# Grafik 2: Heuristik Sabotaj Analizi (Fayda/Hata Farkı)
plt.figure(figsize=(10, 6))
sns.barplot(data=df, x="Senaryo", y="Heuristic_Farki", palette="magma")
plt.title("Hatalı ve Düzeltilmiş Heuristik Arasındaki Utility (Fayda) Farkı")
plt.ylabel("Utility Farkı (Pozitif = H_fixed daha iyi)")
plt.xlabel("Senaryolar")
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.axhline(0, color='black', linewidth=1)
plt.savefig("figures/heuristik_farki.png")

print("Grafikler oluşturuldu ve 'figures' klasörüne başarıyla kaydedildi!")
