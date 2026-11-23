"""进战延迟（用户 2026-11-21）：「队友中，本场战斗里队友最早开始战斗的时间，和自己开始战斗的时间差」，
「只适用于自己 50 码内有队友开始战斗的情况」。

每个角色每次 status 都会调 sample()（brain._hist_add）。看到某个队友从脱战变成战斗、那一刻离我 ≤ JOIN_R 码、
我还没在战斗，就开一个「待加入」：
  - 我在这个队友的这场战斗里也进了战斗 → 记一条 lag = 我进战时间 − 队友最早进战时间；
  - 队友脱战了（或 MAX_WAIT 秒）我还没进战 → 记一条 missed，lag 记成队友这场打了多久。
我比所有 50 码内的队友先进战（或同时，1 秒内）→ 记 lag 0。
写到 bot/join_lag.jsonl：{ts, name, party, first, lag, missed, dist}。
"""
import json
import math
import os
import threading
import time

JOIN_R = 50          # 码
MAX_WAIT = 90        # 秒：等这么久还没进战，按没跟上记
OUT = os.path.join(os.path.dirname(__file__), "join_lag.jsonl")

_ST = globals().get("_ST") or {"combat": {}, "start": {}, "pos": {}, "pend": {}, "lock": threading.Lock()}
_ST.setdefault("dead", {})


def _p(st):
    p = (st or {}).get("pos")
    return (p.get("x"), p.get("y")) if isinstance(p, dict) and p.get("x") is not None else None


def _write(rec):
    try:
        with open(OUT, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        pass


def sample(member, party, st):
    """member 的一次状态采样。party 为 None 或单人时不算。"""
    if not isinstance(st, dict) or party is None or len(getattr(party, "members", ()) or ()) < 2:
        return
    name = member.name
    now = time.time()
    alive = (st.get("life") or {}).get("state", "alive") == "alive"
    # 战斗标记会残留（P93），要么 40 码内有真攻击者，要么自己正在 fight() 里
    # 用户 2026-11-24「进战延迟能优化到 5 秒内吗」：治疗 / 控制 / 远程施法的人身边没有攻击者、也不在 fight() 里，
    # 06:49 牧师 06:49:19 起一直在给队友加血、法师 06:49:02 就变羊了，却被记成晚进战 26.8 / 24 秒。
    # 战斗标记在、6 秒内自己发出过施法，也算已经参战
    inc = alive and bool(st.get("combat")) and (
        any((a.get("distance") or 99) <= 40 for a in st.get("attacker_details") or [])
        or bool(getattr(member, "_fighting", False))
        or now - getattr(member, "_cast_t", 0) < 6)
    with _ST["lock"]:
        was = _ST["combat"].get(name, False)
        _ST["combat"][name] = inc
        pos = _p(st)
        if pos:
            _ST["pos"][name] = pos
        if inc and not was:
            _ST["start"][name] = now
            _on_enter(member, party, now)
        elif was and not inc:
            _ST["start"].pop(name, None)
            _ST.setdefault("left", {})[name] = now
            _on_leave(name, now)
        if not alive:
            # 用户 2026-11-21「进战延迟非常高」：16:28 队长死后跑尸，队友打怪被记成他晚进战 84 / 67 / 40 秒。
            # 死亡 / 灵魂状态的人不算在等，已经开的待加入直接作废
            _ST["pend"].pop(name, None)
            _ST["dead"][name] = now
        _expire(now)


def _on_enter(member, party, now):
    me = member.name
    mp = _ST["pos"].get(me)
    # 我进战：有等我的待加入 → 记 lag
    pend = _ST["pend"].pop(me, None)
    if pend:
        _write({"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "name": me, "party": getattr(party, "name", None),
                "first": pend["first"], "lag": round(now - pend["t0"], 1), "missed": False, "dist": pend["dist"],
                "split": pend.get("split", False)})
        return
    # 没有待加入：看 50 码内是不是已经有人在打（1 秒内算同时），没有就记 0（我是最早的）
    near = []
    for x in party.members:
        if x.name == me:
            continue
        xp = _ST["pos"].get(x.name)
        if mp and xp and math.dist(mp, xp) <= JOIN_R:
            near.append(x.name)
    started = [(t, n) for n, t in _ST["start"].items() if n in near and n != me]
    if started:
        t0, first = min(started)
        lag = now - t0
        # 同一场战斗里我早就打过（多只怪轮流打，两只之间战斗标记断了一下）：重新进战不是「晚到」，不记。
        # 06:49:26 潜行者 06:49:02 就在打，换下一只时被记成晚进战 23.4 秒
        if _ST.get("left", {}).get(me, 0) > t0:
            return
        if lag > 1:
            d = math.dist(mp, _ST["pos"][first]) if mp and _ST["pos"].get(first) else None
            _write({"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "name": me, "party": getattr(party, "name", None),
                    "first": first, "lag": round(lag, 1), "missed": False, "dist": round(d) if d else None,
                    "split": _split(party, next((y for y in party.members if y.name == first), None))})
            return
    if near:
        _write({"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "name": me, "party": getattr(party, "name", None),
                "first": me, "lag": 0.0, "missed": False, "dist": 0})
    # 我先进战：50 码内还没进战的队友开「待加入」
    for x in party.members:
        if x.name == me or _ST["combat"].get(x.name) or x.name in _ST["pend"]:
            continue
        if now - _ST["dead"].get(x.name, 0) < 5:       # 刚采到死亡 / 灵魂状态：不算
            continue
        xp = _ST["pos"].get(x.name)
        if mp and xp and math.dist(mp, xp) <= JOIN_R:
            _ST["pend"][x.name] = {"t0": now, "first": me, "dist": round(math.dist(mp, xp)),
                                    "party": getattr(party, "name", None), "split": _split(party, member)}


def _split(party, who=None):
    """分头打怪模式（怪几下就死，各自找怪打）：带头的人打的正是这类怪时，队友各打各的，不算没跟上"""
    try:
        import brain as B
        names = B.split_names(party)
        if not names:
            return False
        if who is None:
            return False
        tn = (getattr(who, "_tgt_ent", None) or {}).get("name")
        return bool(tn) and tn in names
    except Exception:   # noqa: BLE001
        return False


def _on_leave(name, now):
    # 带头的人脱战了，还在等的人按没跟上记。带头的人进战不到 BLIP_S 秒就脱战（战斗标记闪一下、目标早死了）不算一场
    for who, p in list(_ST["pend"].items()):
        if p["first"] == name:
            _ST["pend"].pop(who, None)
            if now - p["t0"] < BLIP_S:
                continue
            _write({"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "name": who, "party": p.get("party"),
                    "first": name, "lag": round(now - p["t0"], 1), "missed": True, "dist": p["dist"],
                    "split": p.get("split", False)})


BLIP_S = 3.0


def _expire(now):
    for who, p in list(_ST["pend"].items()):
        if now - p["t0"] > MAX_WAIT:
            _ST["pend"].pop(who, None)
            _write({"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "name": who, "party": p.get("party"),
                    "first": p["first"], "lag": round(now - p["t0"], 1), "missed": True, "dist": p["dist"],
                    "split": p.get("split", False)})
