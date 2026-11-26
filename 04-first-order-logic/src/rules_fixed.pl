% Corrected rule set.
%
% Fixes over the completed LLM rule set:
%   E5  cyclic rules       -> loop removed, visited set in the chaining engine
%   E6  unsafe negation    -> "cannot prove risky" routes to NeedsHumanReview, not Safe
%   E7  overgeneralisation -> "has a link" is no longer sufficient for Safe

% 10.1 Şüpheli Mesaj Kuralları
Suspicious(x) :- SenderUnknown(x), HasLink(x).
Suspicious(x) :- DomainMismatch(x).
Suspicious(x) :- Urgent(x), RequestsCredential(x).
Suspicious(x) :- Urgent(x), RequestsPayment(x).

% 10.2 Kanal Bazlı Risk Kuralları
PhishingRisk(x) :- Email(x), Suspicious(x), HasLink(x).
SmishingRisk(x) :- SMS(x), Suspicious(x), HasLink(x).
VishingRisk(x) :- Voice(x), Suspicious(x), AuthorityClaim(x).

% 10.3 Yüksek Risk Kuralları
HighRisk(x) :- RequestsCredential(x), DomainMismatch(x).
HighRisk(x) :- RequestsPayment(x), Urgent(x), SenderUnknown(x).
HighRisk(x) :- HasAttachment(x), MacroRisk(x).
NeedsHumanReview(x) :- HighRisk(x).
NeedsHumanReview(x) :- PhishingRisk(x), RequestsCredential(x).
NeedsHumanReview(x) :- SmishingRisk(x), RequestsPayment(x).
NeedsHumanReview(x) :- VishingRisk(x), RequestsCredential(x).

% 11. YAPILAN DÜZELTMELER:
% - Döngü üreten kurallar (11.1) tamamen kaldırıldı.
% - Her linki yüksek risk sanan yanlış genelleme (11.2) silindi.
% - Niceleyici hatası olan (11.4) Safe(x) :- HasLink(x) kuralı silindi.
% - Eksik bağlam (11.3) düzeltildi: PriorThread olsa bile kimlik bilgisi isteniyorsa incelemeye alınır.
NeedsHumanReview(x) :- PriorThread(x), RequestsCredential(x).
