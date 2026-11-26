% LLM Tarafından Üretilen Ham Kural Seti (raw_llm_rules.pl)
% Prompt: Sentetik mesaj özelliklerinden phishing riskini tespit eden kural sistemi tasarla...

Suspicious(x) :- NeedsHumanReview(x).
NeedsHumanReview(x) :- Suspicious(x). % HATA (E5): Sonsuz döngü!

Safe(x) :- HasLink(x). % HATA (E7): Aşırı genelleme (Her linkli mesaj güvenli sanılmış)
Safe(x) :- not(HighRisk(x)). % HATA (E6): Unsafe negation. Yüksek risk yoksa güvenli sanılmış.