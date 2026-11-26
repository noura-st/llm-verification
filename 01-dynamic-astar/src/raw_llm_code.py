# LLM (Gemini) Tarafından Üretilen Ham Kod (Hatalı Sürüm)
import heapq

def astar_llm_raw(graph, start, target):
    # HATA E5: Durum sadece 'node' olarak tutulmuş
    open_set = []
    heapq.heappush(open_set, (0, start, [start]))
    g_score = {start: 0}
    
    while open_set:
        f, u, path = heapq.heappop(open_set)
        if u == target:
            return path
            
        for v, edge in graph[u].items():
            # HATA E10: Karantina cezası yok
            # HATA E3: Dinamik heuristik ve zaman adımı hesabı yok
            tentative_g = g_score[u] + edge['base_cost']
            if tentative_g < g_score.get(v, float('inf')):
                g_score[v] = tentative_g
                h = 2.0  # Statik heuristik
                heapq.heappush(open_set, (tentative_g + h, v, path + [v]))
    return None