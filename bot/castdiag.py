"""施法诊断（用户 2026-11-20：查清读条为什么被打断）。

1. 记录每个角色的 MCP 调用：时间、工具、参数摘要、发起线程（队长线程会给队员下 follow / move_to）。
2. 读条施法时，在读条中途和结束各取一次 status：位置、攻击者、血量、光环。
3. 服务器回报「cast failed: X (interrupted)」时，找到最近那次 X 的读条，判断原因，写进 bot/cast_diag.jsonl：
   - self_move / other_move：读条期间这个角色被下了 move_to / follow（本线程或别的线程）
   - self_cast：读条期间又发了别的施法 / 用物品
   - moved：没发移动指令但位置变了 >1 码（服务器跟随、被击退）
   - cc：身上出现昏迷 / 恐惧 / 沉默类光环
   - hit：期间被打（1.12 被打只延迟读条，一般不打断；被打断法术如 Kick/Pummel 会打断）
   - unknown：都不是
由 brain.py 每次热更新时 reload；ENABLED=False 关闭（不再多调 status）。
"""
import collections
import json
import math
import os
import threading
import time

ENABLED = True
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "cast_diag.jsonl")
ACTION = {"move_to", "follow", "stop_follow", "cast", "use_item", "attack", "interact", "loot", "gather",
          "face", "use_object", "craft", "stop_attack", "target"}
CC_WORDS = ("Stun", "Fear", "Silence", "Sleep", "Incapacit", "Polymorph", "Gouge", "Sap", "Bash", "Charge Stun",
            "Hammer of Justice", "Intimidat", "Psychic Scream", "Kidney", "Cheap Shot", "Knockdown", "Daze")
_lock = threading.Lock()
CALLS = globals().get("CALLS", collections.defaultdict(lambda: collections.deque(maxlen=200)))
CASTS = globals().get("CASTS", collections.defaultdict(lambda: collections.deque(maxlen=40)))
DONE = globals().get("DONE", set())


def note_call(agent, tool, args):
    if tool not in ACTION:
        return
    a = dict(args or {})
    CALLS[agent.n].append((time.time(), tool, {k: a[k] for k in ("spell", "target", "x", "y", "item") if k in a},
                           threading.current_thread().name))


def _pos(st):
    p = (st or {}).get("pos")
    if isinstance(p, dict):
        return (p.get("x"), p.get("y"), p.get("z"))
    if isinstance(p, (list, tuple)) and len(p) >= 3:
        return tuple(p[:3])
    return None


def _snap(m):
    try:
        st = m.a.call("status")
    except Exception:   # noqa: BLE001
        return None
    if not isinstance(st, dict):
        return None
    auras = [a.get("name") if isinstance(a, dict) else str(a) for a in st.get("auras") or []]
    return {"t": time.time(), "pos": _pos(st), "hp": st.get("hp_pct"), "att": st.get("attackers") or 0,
            "atk": [(x.get("name"), x.get("distance")) for x in st.get("attacker_details") or []][:4],
            "auras": auras, "casting": st.get("casting"), "follow": st.get("following"),
            # 服务器 0.0.1.001974 起 status 有 casting（不读条为 null）；旧服务端这个键不存在
            "has_casting": "casting" in st}


def _left_s(s):
    """status.casting 里的真实剩余读条时间（秒）；不在读条返回 None（要先看 s['has_casting']）。"""
    c = (s or {}).get("casting")
    if isinstance(c, dict) and isinstance(c.get("left_ms"), (int, float)):
        return max(0.0, c["left_ms"] / 1000.0)
    return None


def cast_and_watch(m, name, ct, target):
    """读条期间代替 time.sleep，并等够服务器的「被打推迟」时间。

    服务器（Spell::Delayed）每挨一下打把读条往后推 1.0 / 0.8 / 0.6 / 0.4 / 0.2 秒（之后每下 0.2，最多推回满读条）；
    读条中位置一变就取消（Spell::update 的移动检查）。原来固定睡 ct+0.2 秒，挨打时读条还没完就发下一个施法，
    新施法把还在读的那个顶掉，服务器报 (interrupted)（21:20 诊断 14 次里 9 次读条期间正在挨打）。
    现在挨打时每 0.4 秒看一次血量，掉血就按服务器规则加推迟时间。"""
    t0 = time.time()
    rec = {"spell": name, "t0": t0, "ct": ct, "target": target, "snaps": [], "delay": 0.0}
    rec["pos0"] = _pos(m.st)
    CASTS[m.a.n].append(rec)
    # 用户 2026-11-21「加快出手」：cast 调用返回时服务器已经开始读条（请求在路上就开始了），
    # 等 ct + 0.08 秒就够，原来多等 0.2 秒；没挨打时最后也不再多调一次 status（≈0.2 秒）
    end = t0 + ct + 0.08
    hit = bool((m.st or {}).get("attackers") or (m.st or {}).get("attacker_details"))
    if not ENABLED and not hit:
        time.sleep(ct + 0.08)
        return
    hp = (m.st or {}).get("hp_pct")
    n = 0
    server_left = False        # 服务器是否报真实剩余时间（status.casting 键存在）
    while time.time() < end:
        time.sleep(min(0.4, max(0.05, end - time.time())))
        if not hit and len(rec["snaps"]) >= 1:
            continue                                   # 没挨打：拍一张中途快照就够了
        s = _snap(m)
        if not s:
            continue
        rec["snaps"].append(s)
        hit = hit or bool(s["att"])
        if s.get("has_casting"):
            # benilla#166：服务器给真实剩余时间（已含被打推迟、引导被削短），按它等，不再按掉血猜
            server_left = True
            left = _left_s(s)
            if left is None:
                if time.time() - t0 >= 0.5:            # 刚发的 cast 还没开始读时也是 null，所以要过了 0.5 秒才算读完
                    break
            else:
                old = end
                end = time.time() + left + 0.08
                rec["delay"] += max(0.0, end - old)
            hp = s["hp"] if s["hp"] is not None else hp
            continue
        if hp is not None and s["hp"] is not None and s["hp"] < hp:
            d = 1.0 - 0.2 * n if n < 5 else 0.2
            n += 1
            # 推迟不会超过「重新读满」：剩余时间最多回到 ct
            end = min(end + d, time.time() + ct + 0.08)
            rec["delay"] += d
        hp = s["hp"] if s["hp"] is not None else hp
    if not hit:
        return
    s = _snap(m)
    if s:
        rec["snaps"].append(s)
        # 挨过打的读条：等到的时间到了，再问一次服务器读完没有（最后一下打在上一次快照之后会再推迟）
        for _ in range(4):
            if not (server_left or s.get("has_casting")):
                break
            left = _left_s(s)
            if left is None:
                break
            time.sleep(left + 0.08)
            rec["delay"] += left + 0.08
            s = _snap(m)
            if not s:
                break
            rec["snaps"].append(s)


def on_interrupted(m, spell, ev_t, log):
    if not ENABLED:
        return
    recs = [r for r in CASTS[m.a.n] if r["spell"] == spell and r["t0"] <= ev_t and id(r) not in DONE]
    if not recs:
        return
    r = recs[-1]
    DONE.add(id(r))
    if len(DONE) > 2000:
        DONE.clear()
    t0, t1 = r["t0"], r["t0"] + r["ct"] + r.get("delay", 0) + 0.3
    me = threading.current_thread().name
    during = [c for c in CALLS[m.a.n] if t0 + 0.05 < c[0] < t1]
    causes = []
    for t, tool, a, th in during:
        if tool in ("move_to", "follow"):
            causes.append(("self_move" if th == me else "other_move", f"{tool}@{round(t - t0, 1)}s 线程 {th}"))
        elif tool in ("cast", "use_item", "craft", "gather", "interact", "use_object"):
            causes.append(("self_cast" if th == me else "other_cast", f"{tool} {a}@{round(t - t0, 1)}s 线程 {th}"))
    pts = [r.get("pos0")] + [s["pos"] for s in r["snaps"]]
    pts = [p for p in pts if p and None not in p]
    moved = max((math.dist(pts[0][:2], p[:2]) for p in pts[1:]), default=0) if pts else 0
    if moved > 1.0 and not any(c[0].endswith("move") for c in causes):
        fl = [s.get("follow") for s in r["snaps"] if s.get("follow")]
        causes.append(("moved", f"位置变了 {round(moved, 1)} 码" + (f"（服务器跟随 {fl[0]}）" if fl else "")))
    auras = {a for s in r["snaps"] for a in s["auras"] if a}
    cc = [a for a in auras if any(w.lower() in a.lower() for w in CC_WORDS)]
    if cc:
        causes.append(("cc", "光环 " + "、".join(sorted(cc))))
    att = max((s["att"] for s in r["snaps"]), default=0)
    hps = [s["hp"] for s in r["snaps"] if s["hp"] is not None]
    if att:
        causes.append(("hit", f"攻击者 {att}：" + "、".join(f"{n}({d})" for n, d in
                                                          (r["snaps"][-1]["atk"] if r["snaps"] else []))
                       + (f"，血量 {hps[0]}→{hps[-1]}" if len(hps) > 1 else "")))
    if not causes:
        causes.append(("unknown", f"快照 {len(r['snaps'])} 个"))
    out = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), "name": m.name, "spell": spell, "ct": r["ct"],
           "cause": causes[0][0], "causes": causes, "delay": round(r.get("delay", 0), 1), "moved": round(moved, 1), "calls": [
               (round(t - t0, 2), tool, a, th) for t, tool, a, th in CALLS[m.a.n] if t0 - 1 < t < t1]}
    with _lock:
        with open(OUT, "a", encoding="utf-8") as f:
            f.write(json.dumps(out, ensure_ascii=False) + "\n")
    log(m.a, f"[读条诊断] {spell} 被打断：" + "；".join(f"{k} {v}" for k, v in causes[:3]))
