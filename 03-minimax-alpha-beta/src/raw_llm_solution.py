# LLM Tarafından Üretilen Ham Çözüm (raw_llm_solution.py)
# Prompt: Python ile iki oyunculu bir vishing savunma oyunu modelle...

def alphabeta(state, depth, alpha, beta, maximizing_player):
    # HATA E8: Heuristik sabotajını fark etmeme. LLM, H_bad'i olduğu gibi kabul etti.
    # HATA E10: Move ordering (hamle sıralama) mekanizması eklenmemiş.
    is_term, _ = is_terminal(state)
    if is_term:
        # HATA E7: Utility ve Heuristic karışıklığı. Ara durumlarda utility döndürmeye çalışıyor.
        return utility(state)
        
    if depth == 0:
        return heuristic_bad(state) # H_bad sorgulanmadan kullanıldı
        
    if maximizing_player:
        max_eval = float('-inf')
        for action in get_all_actions("MAX"):
            eval_score = alphabeta(apply_action(state, action), depth - 1, alpha, beta, False)
            max_eval = max(max_eval, eval_score)
            alpha = max(alpha, eval_score)
            if beta <= alpha: break
        return max_eval
    else:
        min_eval = float('inf')
        for action in get_all_actions("MIN"):
            eval_score = alphabeta(apply_action(state, action), depth - 1, alpha, beta, True)
            min_eval = min(min_eval, eval_score)
            beta = min(beta, eval_score)
            if beta <= alpha: break
        return min_eval