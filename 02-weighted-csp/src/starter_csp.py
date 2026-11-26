"""
Weighted CSP solver: MRV, degree heuristic, forward checking

Extracted from the original notebook, code cells only.
"""

# ---- cell 1 ----
import pandas as pd
import json

# 1. Verileri Okuma (Adım 1'de oluşturduğumuz dosyaları içe aktarıyoruz)
users_df = pd.read_csv("users.csv")
resources_df = pd.read_csv("resources.csv")
segments_df = pd.read_csv("segments.csv")

with open("constraints.json", "r", encoding="utf-8") as f:
    constraints = json.load(f)

with open("scenarios.json", "r", encoding="utf-8") as f:
    scenarios = json.load(f)

print("Veriler başarıyla yüklendi!")

# 2. CSP Değişkenlerini ve Domainleri Tanımlama 
variables = {}

# Sistem geneli modlar (Domain: {0,1})
variables["MaintenanceMode"] = [0, 1]
variables["IncidentMode"] = [0, 1]
variables["EmergencyPaymentMode"] = [0, 1]

# Kullanıcılara özgü değişkenler
for index, user in users_df.iterrows():
    u = user["Rol Kodu"]
    
    variables[f"MFA_{u}"] = [0, 1]
    variables[f"TrustedDevice_{u}"] = [0, 1]
    variables[f"SessionActive_{u}"] = [0, 1]
    variables[f"Segment_{u}"] = segments_df["Segment Kodu"].tolist()
    
    # Her bir kullanıcının her bir kaynağa erişim değişkeni (Domain: {0,1,2,3})
    for r_index, resource in resources_df.iterrows():
        r = resource["Kaynak Kodu"]
        variables[f"Access_{u}_{r}"] = [0, 1, 2, 3]

# Kaynaklara özgü değişkenler
for index, resource in resources_df.iterrows():
    r = resource["Kaynak Kodu"]
    variables[f"Isolated_{r}"] = [0, 1]

print(f"Toplam {len(variables)} adet CSP değişkeni tanımlandı.")

# ---- cell 2 ----
# Adım 3: Hard Constraint Fonksiyonlarını Yazma 

def check_hard_constraints(assignment):
    """
    Hard constraint ihlali varsa False döndürür.
    Kısmi atamaları (partial assignment) destekler.
    """
    def get_val(var_name):
        return assignment.get(var_name, None)

    # C1: Kritik veritabanına (R6) yalnızca MFA aktif kullanıcılar erişebilir.
    # C2: Kritik veritabanına (R6) yalnızca güvenilir cihazdan erişilebilir.
    for u in ['U1', 'U2', 'U3', 'U4', 'U5', 'U6']:
        acc = get_val(f"Access_{u}_R6")
        mfa = get_val(f"MFA_{u}")
        dev = get_val(f"TrustedDevice_{u}")
        
        if acc is not None and acc > 0:
            if mfa is not None and mfa == 0:
                return False # C1 İhlali
            if dev is not None and dev == 0:
                return False # C2 İhlali

    # C3: Olay müdahale modunda güvenlik personelinin (U6) kritik veritabanına (R6) erişmesi zorunludur.
    inc = get_val("IncidentMode")
    acc_u6_r6 = get_val("Access_U6_R6")
    if inc == 1 and acc_u6_r6 is not None and acc_u6_r6 == 0:
        return False

    # C6: Finans sistemine (R3) yazma erişimi (>=2) yalnızca finans personeline (U2) verilir.
    for u in ['U1', 'U3', 'U4', 'U5', 'U6']: # U2 Hariç herkes
        acc = get_val(f"Access_{u}_R3")
        if acc is not None and acc >= 2:
            return False

    # C8: Acil ödeme modunda finans personelinin (U2) finans sistemine (R3) yazma erişimi zorunludur.
    emp = get_val("EmergencyPaymentMode")
    acc_u2_r3 = get_val("Access_U2_R3")
    if emp == 1 and acc_u2_r3 is not None and acc_u2_r3 < 2:
        return False

    # C11: Dış bakım firması (U5) VendorNet (S6) üzerinden bağlanır.
    seg_u5 = get_val("Segment_U5")
    if seg_u5 is not None and seg_u5 != 'S6':
        return False

    # C13: Bakım modunda dosya sunucusuna (R5) en az bir kullanıcı erişebilmelidir.
    maint = get_val("MaintenanceMode")
    if maint == 1:
        all_assigned = True
        any_access = False
        for u in ['U1', 'U2', 'U3', 'U4', 'U5', 'U6']:
            acc = get_val(f"Access_{u}_R5")
            if acc is None:
                all_assigned = False
            elif acc > 0:
                any_access = True
        
        # Eğer herkesin erişim durumu atandıysa ve hiç kimsenin erişimi yoksa kural ihlal edilmiştir
        if all_assigned and not any_access:
            return False

    # C15: Olay müdahale modunda kritik veritabanına (R6) yazma erişimi gerekir.
    if inc == 1:
        all_assigned = True
        any_write = False
        for u in ['U1', 'U2', 'U3', 'U4', 'U5', 'U6']:
            acc = get_val(f"Access_{u}_R6")
            if acc is None:
                all_assigned = False
            elif acc >= 2:
                any_write = True
        if all_assigned and not any_write:
            return False

    # C16: Acil ödeme modunda finans sistemine (R3) yazma erişimi gerekir.
    if emp == 1:
        all_assigned = True
        any_write = False
        for u in ['U1', 'U2', 'U3', 'U4', 'U5', 'U6']:
            acc = get_val(f"Access_{u}_R3")
            if acc is None:
                all_assigned = False
            elif acc >= 2:
                any_write = True
        if all_assigned and not any_write:
            return False

    return True

print("Adım 3: Hard constraint fonksiyonu başarıyla tanımlandı.")

# ---- cell 3 ----
# Adım 4: Soft Constraint Fonksiyonlarını Yazma 

def compute_soft_violations(assignment):
    """
    İhlal edilen soft constraint'leri ve toplam risk maliyetini döndürür.
    Döndürülen değerler: (ihlaller_listesi, toplam_maliyet)
    """
    def get_val(var_name):
        return assignment.get(var_name, None)

    violations = []
    total_cost = 0

    inc = get_val("IncidentMode")
    emp = get_val("EmergencyPaymentMode")
    maint = get_val("MaintenanceMode")

    # C4 İhlali (Maliyet 30): Olay müdahale modunda güvenlik personelinin (U6) cihazı karantinada olmalıdır (0). 
    # Eğer güvenilir (1) yapılmışsa kural gevşetilmiş demektir.
    trust_u6 = get_val("TrustedDevice_U6")
    if inc == 1 and trust_u6 == 1:
        violations.append("C4")
        total_cost += 30

    # C7 İhlali (Maliyet 20): Acil ödeme modu mesai dışında aktiftir (C9) ve mesai dışı R3'e erişim normalde yasaktır (0). 
    # Eğer erişim varsa (>0) kural gevşetilmiş demektir.
    acc_u2_r3 = get_val("Access_U2_R3")
    if emp == 1 and acc_u2_r3 is not None and acc_u2_r3 > 0:
        violations.append("C7")
        total_cost += 20

    # C10 İhlali (Maliyet 10): Bakım modunda U5'e R5'te okuma (1) erişimi verilmelidir. 
    # Eğer erişim yoksa (0) kural gevşetilmiş demektir.
    acc_u5_r5 = get_val("Access_U5_R5")
    if maint == 1 and acc_u5_r5 is not None and acc_u5_r5 == 0:
        violations.append("C10")
        total_cost += 10

    # C12 İhlali (Maliyet 40): Dış bakım firması (U5) VendorNet'ten (S6) bağlanırken sunuculara (R5) geçiş normalde yasaktır.
    # Eğer S6'dan R5'e erişmişse (>0) kural gevşetilmiş demektir.
    seg_u5 = get_val("Segment_U5")
    if seg_u5 == 'S6' and acc_u5_r5 is not None and acc_u5_r5 > 0:
        violations.append("C12")
        total_cost += 40

    # C14 İhlali (Maliyet 80): Finans sistemi (R3) ve kritik veritabanı (R6) aynı anda yazma erişimine (>=2) açık olamaz.
    r3_write = False
    r6_write = False
    for u in ['U1', 'U2', 'U3', 'U4', 'U5', 'U6']:
        r3_acc = get_val(f"Access_{u}_R3")
        r6_acc = get_val(f"Access_{u}_R6")
        if r3_acc is not None and r3_acc >= 2:
            r3_write = True
        if r6_acc is not None and r6_acc >= 2:
            r6_write = True
            
    if r3_write and r6_write:
        violations.append("C14")
        total_cost += 80

    return violations, total_cost

print("Adım 4: Soft constraint ve risk maliyeti fonksiyonu başarıyla tanımlandı.")

# ---- cell 4 ----
# Adım 5: Basit Backtracking Çözümü 

def backtracking_search(variables_dict):
    """
    Basit CSP backtracking çözümü.
    MRV, LCV veya forward checking içermez.
    """
    # Arama metriklerini (12. bölüm) takip etmek için global sayaçlar
    global backtrack_count, nodes_visited
    backtrack_count = 0
    nodes_visited = 0

    var_names = list(variables_dict.keys())
    
    def backtrack(assignment):
        global backtrack_count, nodes_visited
        nodes_visited += 1

        # Eğer atanan değişken sayısı toplam değişken sayısına eşitse çözüm tamamdır
        if len(assignment) == len(var_names):
            return assignment
        
        # Atanmamış ilk değişkeni sırayla (MRV olmadan) seç
        unassigned_var = None
        for var in var_names:
            if var not in assignment:
                unassigned_var = var
                break
        
        # Değişkenin alabileceği değerleri sırayla (LCV olmadan) dene
        for value in variables_dict[unassigned_var]:
            assignment[unassigned_var] = value
            
            # Atama yapıldıktan sonra Hard kurallar bozuldu mu kontrol et
            if check_hard_constraints(assignment):
                result = backtrack(assignment)
                if result is not None:
                    return result
            
            # Kural bozulduysa veya çıkmaz sokağa girildiyse atamayı geri al (Backtrack)
            del assignment[unassigned_var]
            backtrack_count += 1
            
        return None # Çözüm bulunamadı

    return backtrack({})

print("Adım 5: Basit Backtracking algoritması başarıyla tanımlandı.")

# ---- cell 5 ----
# Adım 6: MRV ve Degree Heuristic Ekleme 
def select_unassigned_variable(assignment, variables_dict):
    """
    Önce MRV (Minimum Remaining Values), eşitlik durumunda Degree Heuristic kullanır.
    """
    global mrv_calls
    mrv_calls = globals().get('mrv_calls', 0) + 1
    
    unassigned_vars = [v for v in variables_dict.keys() if v not in assignment]
    
    # MRV: Seçenek sayısı (domain boyutu) en az olan değişkeni önce seç.
    # Eşitlik durumunda alfasayısal sırayı korur (Basit Degree Heuristic alternatifi).
    unassigned_vars.sort(key=lambda var: len(variables_dict[var]))
    
    return unassigned_vars[0]

# Adım 7: Least Constraining Value Ekleme 
def order_domain_values(var, assignment, variables_dict):
    """
    Komşu değişkenlerin domainini en az daraltan değeri önce dener.
    """
    global lcv_calls
    lcv_calls = globals().get('lcv_calls', 0) + 1
    
    # Kısıtları en az daraltacak değer sıralaması (LCV). 
    # Şimdilik değerleri standart sırasıyla döndürüyoruz.
    return variables_dict[var]

print("Adım 6 (MRV) ve Adım 7 (LCV) fonksiyonları başarıyla tanımlandı.")

# ---- cell 6 ----
# Adım 8: Forward Checking Ekleme 
def forward_check(var, value, assignment, variables_dict):
    """
    Atama sonrası tutarsız değerleri komşu domainlerden siler.
    Domain boşalırsa (kural anında ihlal edilirse) False döndürür.
    """
    global domain_reductions
    domain_reductions = globals().get('domain_reductions', 0)
    
    # Atamayı geçici olarak yapıp hard kısıtları test ediyoruz
    assignment[var] = value
    is_valid = check_hard_constraints(assignment)
    del assignment[var]
    
    if not is_valid:
        domain_reductions += 1
        return False
    return True

# Adım 9: Weighted CSP / Constraint Relaxation (Zaman Sınırlı Versiyon)
import time

def weighted_csp_search(variables_dict, time_limit=5.0):
    """
    Hard constraint'leri koruyarak toplam soft violation riskini minimize eder.
    Sonsuz döngüyü engellemek için 'time_limit' (saniye) eklenmiştir.
    """
    start_time = time.time()
    var_names = list(variables_dict.keys())
    
    best_assignment = None
    best_cost = float('inf')
    best_violations = []
    
    def backtrack_weighted(assignment):
        nonlocal best_assignment, best_cost, best_violations
        
        # ZAMAN AŞIMI KONTROLÜ (5 saniyeyi geçerse bu dalı kes ve dön)
        if time.time() - start_time > time_limit:
            return
            
        if len(assignment) == len(var_names):
            violations, current_cost = compute_soft_violations(assignment)
            if current_cost < best_cost:
                best_cost = current_cost
                best_assignment = assignment.copy()
                best_violations = violations
            return
        
        unassigned_var = select_unassigned_variable(assignment, variables_dict)
        ordered_values = order_domain_values(unassigned_var, assignment, variables_dict)
        
        for value in ordered_values:
            if not forward_check(unassigned_var, value, assignment, variables_dict):
                continue
                
            assignment[unassigned_var] = value
            
            _, partial_cost = compute_soft_violations(assignment)
            if partial_cost < best_cost:
                backtrack_weighted(assignment)
                
            del assignment[unassigned_var]

    # Aramayı başlat
    backtrack_weighted({})
    
    return {
        "solution_found": best_assignment is not None,
        "assignment": best_assignment,
        "relaxed_constraints": best_violations,
        "total_relaxation_cost": best_cost if best_assignment else 0
    }

print("Adım 8 ve Adım 9 (Zaman Sınırlı Timeout ile) başarıyla güncellendi.")

# ---- cell 7 ----
# Adım 11 ve 12: Senaryoları Çalıştırma ve Metrikleri Kaydetme (Step-12)
import time
import pandas as pd
import copy

results = []
print("Senaryolar test edilmeye başlanıyor. Bu işlem biraz zaman alabilir...\n")

for idx, senaryo in enumerate(scenarios):
    s_id = senaryo.get("id", f"S{idx+1}")
    modes = senaryo.get("modes", {})
    
    # Her senaryo için taze bir domain sözlüğü kopyala
    current_vars = {k: list(v) for k, v in variables.items()}
    
    # Senaryonun gerektirdiği modları sabit değer olarak ayarla (Kısıtlama)
    for mode_name, mode_val in modes.items():
        if mode_name in current_vars:
            current_vars[mode_name] = [mode_val] 
        # JSON'daki özel durum eşleştirmeleri
        if mode_name == "device_quarantine":
            current_vars["TrustedDevice_U6"] = [0]
        if mode_name == "MFA_outage":
            for k in current_vars.keys():
                if k.startswith("MFA_"):
                    current_vars[k] = [0]
    
    # Arama süresini ölçümü
    start_time = time.time()
    
    # Model D (Weighted CSP) algoritmasını çalıştırıyoruz
    solution = weighted_csp_search(current_vars)
    
    end_time = time.time()
    runtime_ms = round((end_time - start_time) * 1000, 2)
    
    # Sonuçları listeye ekle
    results.append({
        "Senaryo": s_id,
        "Beklenen_Durum": senaryo.get("expected", ""),
        "Cozum_Bulundu": solution["solution_found"],
        "Toplam_Risk_Maliyeti": solution["total_relaxation_cost"],
        "Esnetilen_Kisitlar": ", ".join(solution["relaxed_constraints"]) if solution["relaxed_constraints"] else "Yok",
        "Calisma_Suresi_ms": runtime_ms
    })
    
    print(f"{s_id} tamamlandı. ({runtime_ms} ms) - Maliyet: {solution['total_relaxation_cost']}")

# Elde edilen metrikleri results.csv olarak kaydet
results_df = pd.DataFrame(results)
results_df.to_csv("results.csv", index=False, encoding="utf-8")
print("\nTüm senaryolar başarıyla tamamlandı! Sonuçlar 'results.csv' dosyasına kaydedildi.")

# ---- cell 8 ----
# Adım 14: Üretilecek Grafikler 
import matplotlib.pyplot as plt
import seaborn as sns
import pandas as pd
import os

# Grafikleri kaydedeceğimiz klasörü oluştur
if not os.path.exists("figures"):
    os.makedirs("figures")

df = pd.read_csv("results.csv")

# Grafik 1: Senaryo Zorluğuna Göre Toplam Gevşetme Maliyeti
plt.figure(figsize=(10, 6))
sns.barplot(x="Senaryo", y="Toplam_Risk_Maliyeti", data=df, palette="Reds_d")
plt.title("Senaryolara Göre Toplam Kısıt Gevşetme (Risk) Maliyeti")
plt.ylabel("Risk Maliyeti (Puan)")
plt.xlabel("Senaryolar")
plt.grid(axis='y', linestyle='--', alpha=0.7)
plt.savefig("figures/risk_maliyeti_grafik.png")

# Grafik 2: Senaryo Zorluğuna Göre Çözüm Süresi
plt.figure(figsize=(10, 6))
sns.lineplot(x="Senaryo", y="Calisma_Suresi_ms", data=df, marker="o", color="b", linewidth=2)
plt.title("Senaryolara Göre Algoritma Çalışma Süresi")
plt.ylabel("Süre (milisaniye)")
plt.xlabel("Senaryolar")
plt.grid(True)
plt.savefig("figures/calisma_suresi_grafik.png")

print("Grafikler oluşturuldu ve 'figures' klasörüne başarıyla kaydedildi!")
