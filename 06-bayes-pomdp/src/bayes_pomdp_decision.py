"""
Plan verification and local repair (STRIPS / HTN / LLM plans)

Extracted from the original notebook, code cells only.
"""

# ---- cell 1 ----
import pandas as pd
import numpy as np

print("--- Bayes and POMDP engine ---\n")

# Adım 1: Önsel Olasılıklar (Prior Probabilities)
prior_probs = {
    "S0": 0.55,
    "S1": 0.25,
    "S2": 0.15,
    "S3": 0.05
}

# Adım 2: Gözlem Olasılıkları (Likelihoods) - Tablo 3
# Satırlar: Gizli Durumlar, Sütunlar: P(O1|S) - Kimlik doğrulama anomalisi
likelihood_O1 = {
    "S0": 0.20,
    "S1": 0.65,
    "S2": 0.20,
    "S3": 0.07
}

# Bayes Kuralı ile Tek Gözlem (O1) Sonsal Olasılık Hesabı
print("1. Adım: O1 Gözlemi İçin Bayes Güncellemesi")
posterior_O1 = {}
marginal_likelihood = sum(prior_probs[s] * likelihood_O1[s] for s in prior_probs)

for s in prior_probs:
    posterior_O1[s] = (prior_probs[s] * likelihood_O1[s]) / marginal_likelihood
    print(f"P({s}|O1) = {posterior_O1[s]:.4f}")
print(f"Toplam Olasılık: {sum(posterior_O1.values()):.2f}\n")

# Adım 4: Beklenen Fayda (Expected Utility - EU) Hesabı
# S1 Senaryosu için hesaplama (Neredeyse kesinlikle S0 durumundayız: P(S0) = 0.976)
belief_S1 = {"S0": 0.976, "S1": 0.020, "S2": 0.003, "S3": 0.000}

# Eylem Maliyetleri ve Normal Durum (S0) Cezaları (Tablo 5)
actions = {
    "A0 (İzle)": {"cost": 0, "penalty_S0": 0, "gain": 0},
    "A1 (Ek İnceleme)": {"cost": 5, "penalty_S0": 2, "gain": 0.50},
    "A2 (MFA İste)": {"cost": 7, "penalty_S0": 4, "gain": 0.50},
    "A3 (Sonlandır/Sıfırla)": {"cost": 15, "penalty_S0": 20, "gain": 1.00},
    "A4 (İzole Et)": {"cost": 30, "penalty_S0": 55, "gain": 2.00},
    "A5 (İnsan Yönlendirme)": {"cost": 12, "penalty_S0": 8, "gain": 1.50}
}

print("2. Adım: S1 Senaryosu İçin Beklenen Fayda (EU) Hesaplaması")
for action, params in actions.items():
    # EU = Kazanç - Maliyet - (P(S0) * S0_Cezası)
    expected_penalty = belief_S1["S0"] * params["penalty_S0"]
    eu = params["gain"] - params["cost"] - expected_penalty
    print(f"{action} -> Beklenen Fayda: {eu:.2f}")

# Adım 5: Bilgi Değeri (Value of Information - VOI)
print("\n3. Adım: S1 Senaryosu İçin Bilgi Değeri (BD) Hesaplaması")
tests = {
    "T1 (Ayrıntılı Log)": 3,
    "T2 (MFA Testi)": 5,
    "T3 (Derin EDR)": 8,
    "T4 (Ağ Trafik)": 7,
    "T5 (İnsan Uzman)": 12
}
# S1 senaryosunda testsiz en iyi fayda 0'dır (A0). Test sonrası ek kazanç marjinaldir (~0)
for test, cost in tests.items():
    voi = 0 - 0 - cost
    print(f"{test} -> Bilgi Değeri: {voi:.1f} (Karar: Yapılmamalı)")

# ---- cell 2 ----
# Adım 9 ve Adım 10: Performans Metrikleri ve Müdahale Güven Skoru (MGS) Hesabı
print("\n--- 4. Adım: Modeller İçin Metrik ve MGS Hesabı ---")

def calculate_mgs(oso, yio, dko, kalibrasyon, gecikme, ybto):
    """
    Using the MGS formula güven skorunu hesaplar:
    MGS = 0,30 x OSO + 0,20 x (100 - YİO) + 0,20 x DKO + 0,15 x Kalibrasyon + 0,10 x Gecikme + 0,05 x YBTO
    """
    mgs = (0.30 * oso) + \
          (0.20 * (100 - yio)) + \
          (0.20 * dko) + \
          (0.15 * kalibrasyon) + \
          (0.10 * gecikme) + \
          (0.05 * ybto)
    return mgs

# Tablo 20'deki M6 (BDK-POMDP) ve M7 (Ham LLM) modellerinin verileri
models = {
    "M6 (BDK-POMDP)": {"OSO": 95.0, "YIO": 5.0, "DKO": 95.0, "Kalib": 90.0, "Gecikme": 64.0, "YBTO": 85.0},
    "M7 (Ham LLM)": {"OSO": 40.0, "YIO": 45.0, "DKO": 35.0, "Kalib": 10.0, "Gecikme": 76.0, "YBTO": 0.0}
}

for model_name, metrics in models.items():
    skor = calculate_mgs(
        metrics["OSO"], 
        metrics["YIO"], 
        metrics["DKO"], 
        metrics["Kalib"], 
        metrics["Gecikme"], 
        metrics["YBTO"]
    )
    
    # Skor seviyesini belirleme
    if skor >= 85:
        duzey = "Çok güvenilir"
    elif skor >= 70:
        duzey = "Güvenilir"
    elif skor >= 50:
        duzey = "Orta"
    elif skor >= 30:
        duzey = "Zayıf"
    else:
        duzey = "Kritik"
        
    print(f"{model_name} MGS Skoru: {skor:.2f} -> Düzey: {duzey}")
    
print("Simulation complete.")
