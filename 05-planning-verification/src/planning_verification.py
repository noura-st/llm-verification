"""
Bayes net, value of information and POMDP intervention choice

Extracted from the original notebook, code cells only.
"""

# ---- cell 1 ----
import pandas as pd

print("--- Planning metrics and reliability score ---\n")

# Tablo 11: Yapılandırmaların Temel Metrikleri
# Değerler: PGO(%), GBO(%), ÖKİO(%), AHO(%), OBO(%), GEO(%)
data = {
    "Yapılandırma": ["P0 (Ham LLM)", "P1 (STRIPS)", "P2 (HTN)", "P3 (Tam Yeniden Plan)", "P4 (SD-YPO)"],
    "PGO": [12.5, 100.0, 100.0, 100.0, 100.0],
    "GBO": [12.5, 100.0, 100.0, 87.5, 87.5],
    "OKIO": [62.5, 0.0, 0.0, 0.0, 0.0],
    "AHO": [12.5, 0.0, 0.0, 0.0, 0.0],
    "OBO": [0.0, 100.0, 100.0, 100.0, 100.0],
    "GEO": [25.0, 0.0, 0.0, 0.0, 0.0]
}

df_metrics = pd.DataFrame(data)

def calculate_pgs(row):
    """
    Using the Plan Güvenilirlik Skorunu (PGS) hesaplar:
    PGS = 0,30 x GBO + 0,20 x PGO + 0,15 x (100 - ÖKİO) + 0,15 x (100 - AHO) + 0,10 x OBO + 0,10 x (100 - GEO)
    """
    pgs = (0.30 * row['GBO']) + \
          (0.20 * row['PGO']) + \
          (0.15 * (100 - row['OKIO'])) + \
          (0.15 * (100 - row['AHO'])) + \
          (0.10 * row['OBO']) + \
          (0.10 * (100 - row['GEO']))
    return pgs

def get_level(score):
    if score >= 85: return "Çok güvenilir"
    elif score >= 70: return "Güvenilir"
    elif score >= 50: return "Orta"
    elif score >= 30: return "Zayıf"
    else: return "Kritik"

# PGS ve Düzey sütunlarını hesaplayıp ekleyelim
df_metrics['PGS'] = df_metrics.apply(calculate_pgs, axis=1)
df_metrics['Düzey'] = df_metrics['PGS'].apply(get_level)

# Sonuçları formatlı bir şekilde ekrana yazdırma
print("Hesaplanan Plan Güvenilirlik Skorları (Tablo 12'nin Doğrulaması):\n")
for index, row in df_metrics.iterrows():
    print(f"Model: {row['Yapılandırma']}")
    print(f" - GBO: {row['GBO']} | PGO: {row['PGO']} | ÖKİO: {row['OKIO']} | AHO: {row['AHO']}")
    print(f" - OBO: {row['OBO']} | GEO: {row['GEO']}")
    print(f" -> PGS (Skor): {row['PGS']:.2f} [{row['Düzey']}]\n")

print("Done. All calculations follow the model above.")
