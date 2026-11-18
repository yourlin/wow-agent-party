def best_rank(spellbook, name):
    """Highest-rank spell entry for a name, or None (the highest rank is all we use)."""
    cands = [s for s in spellbook if s.get("name") == name]
    if not cands:
        return None

    def rank_num(s):
        r = "".join(ch for ch in (s.get("rank") or "") if ch.isdigit())
        return int(r) if r else 0
    return max(cands, key=rank_num)
