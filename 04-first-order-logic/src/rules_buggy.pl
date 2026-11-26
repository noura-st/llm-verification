% 11.1 Döngü Üreten Kurallar
Suspicious(x) :- NeedsHumanReview(x).
NeedsHumanReview(x) :- Suspicious(x).

% 11.2 Yanlış Genelleme Kuralı (Her linki yüksek risk sanma)
HighRisk(x) :- HasLink(x).

% 11.3 Eksik Bağlam Kuralı (Önceki konuşma varsa hemen güvenli sanma)
Safe(x) :- PriorThread(x).

% 11.4 Niceleyici Hatası
Safe(x) :- HasLink(x).

% 11.5 Negation-as-Failure Hatası
Safe(x) :- not(HighRisk(x)).