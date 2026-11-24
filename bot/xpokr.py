"""经验 OKR（用户 2026-11-24）：团队经验获取效率优先，自己分析做任务快还是刷怪快、组 5 人队快还是分两队快，按数据切换。

目标（O）：全队每小时经验最大化，升级最快。
关键结果（KR）：
  KR1 全队效率：近 3 小时「每人每小时击杀当量」≥ 目标（5 人队时代基线的 1.5 倍）。
      击杀当量 = 经验 ÷ 同级怪的单杀经验（45 + 5 × 等级，cmangos XP::BaseGain 同级时的值），
      这样不同等级的时段可以直接比（20 级一只怪的经验比 15 级多）。
  KR2 每个角色按当前速度升到下一级还要多久。
  KR3 任务经验占比、战斗时间占比（看时间花在哪）。

打法（arm）= 编成 × 活动：
  编成 formation：「5」全队一组；「3+2」A 圣骑 + 潜行 + 牧师、B 战士 + 法师。
      服务器组队经验（Group.cpp RewardGroupAtKill + Formulas.h xp_in_group_rate）：每只怪的经验 × 组队系数
      （1–2 人 1.0、3 人 1.166、5 人 1.4）再按等级分给每个人，5 人队每人只拿单刷的 28%，2 人队各拿 50%。
      任务经验不分摊，每人都拿全额。run.py 只开 A、B 两个队，所以单刷五个人不在可选范围里。
  活动 activity：「quest」照攻略路线做任务；「grind」不追任务目标，只在同级怪多的地方刷怪
      （顺路就近的已完成任务照样交）。
怎么选：每段至少 MIN_SEG 分钟，到时按各打法的估计效率选最高的。实测够 MIN_DATA 人·小时的用实测
（按时间衰减加权，半衰期 HALF_LIFE）；没试够的用这个编成历史时代的效率 × EXPLORE_BONUS 当乐观估计，
所以没试过的打法会被试一段，试下来不如别的就换回去。效率一样时留在现在的打法。
不切换的情况：orders.json 还有用户指令（打副本、护送、指定任务按用户的安排来），离上次换编成不到 SWITCH_COOLDOWN。
换编成：写 bot/roster.json 再重启 wow-bot（run.py 启动时读编成；brain 的 ensure_leader 会让 B 的人退队重组）。
换活动：只写 okr.json，brain.leader_tick 每次读（60 秒缓存）。

每 5 分钟由 metrics/kpi.py 调 evaluate()；写 bot/okr.json（看板、agent 读）和 bot/okr_state.json（各段的记录）。
"""
import json
import math
import os
import sqlite3
import subprocess
import time
from datetime import datetime
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Shanghai")          # char_samples.ts 和 run.log 都是北京时间

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DB = os.path.join(ROOT, "metrics", "metrics.db")
OUT = os.path.join(HERE, "okr.json")
STATE = os.path.join(HERE, "okr_state.json")
ORDERS = os.path.join(HERE, "orders.json")
PIN = os.path.join(HERE, "okr_pin.json")    # 用户指定打法：{"formation", "activity", "why"}；有这个文件就不自动切换
LOG = os.path.join(HERE, "run.log")

MIN_SEG = 60 * 60            # 一段（一种打法）至少跑这么久才比较
MIN_DATA = 3.0               # 实测少于这么多「人·小时」算没试够
HALF_LIFE = 24 * 3600        # 旧数据的权重每 24 小时减半（等级、区域变了，旧的效率参考价值变小）
SWITCH_COOLDOWN = 3 * 3600   # 换编成要重启 bot，两次之间至少隔 3 小时
JUMP = 20000                 # 两次采样之间经验涨这么多是 GM 改等级之类，不算
TARGET_X = 1.5               # KR1 目标 = 基线 × 1.5
EXPLORE_BONUS = 1.1          # 没试够的打法按历史效率 × 1.1 估（乐观估计，好让它被试一段）
FORMATIONS = {"5": {"A": [1, 2, 3, 4, 5]}, "3+2": {"A": [1, 3, 4], "B": [2, 5]}}
ARMS = [("5", "quest"), ("5", "grind"), ("3+2", "quest"), ("3+2", "grind")]
# 历史时代（按 roster.json 记录）：11-19 12:00–11-20 23:38 是 3+2，之后是 5 人队；只当编成的先验，权重按时间衰减
ERAS = [("3+2", "2026-11-19 12:00:00", "2026-11-20 23:38:00"), ("5", "2026-11-20 23:38:00", None)]


def _load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _save(path, obj):
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=1)
    os.replace(path + ".tmp", path)


def base_kill_xp(level):
    return 45 + 5 * max(1, int(level or 1))


def _db():
    return sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=10)


def gains(t0, t1=None):
    """[t0, t1) 里每个角色的 (经验, 击杀当量, 小时数, 最新等级, 最新 xp, 最新 xp_next)。
    t0 / t1 是 "YYYY-MM-DD HH:MM:SS"（char_samples.ts，北京时间）。"""
    q = "SELECT ts, name, level, xp, xp_next, total_xp FROM char_samples WHERE ts >= ?" + (" AND ts < ?" if t1 else "") \
        + " ORDER BY name, ts"
    out, last = {}, {}
    with _db() as c:
        for ts, name, lvl, xp, xpn, tot in c.execute(q, (t0, t1) if t1 else (t0,)):
            g = out.setdefault(name, {"xp": 0, "keq": 0.0, "h": 0.0, "level": lvl, "cur": xp, "next": xpn})
            p = last.get(name)
            if p:
                d = (tot or 0) - (p[1] or 0)
                dt = (_epoch(ts) - p[0]) / 3600
                if 0 <= d < JUMP and 0 < dt < 0.5:          # 采样断了半小时以上的那段不算时间
                    g["xp"] += d
                    g["keq"] += d / base_kill_xp(lvl)
                    g["h"] += dt
            last[name] = (_epoch(ts), tot)
            g.update(level=lvl, cur=xp, next=xpn)
    return out


def _sum(g):
    keq = sum(v["keq"] for v in g.values())
    h = sum(v["h"] for v in g.values())
    return keq, h, sum(v["xp"] for v in g.values())


def formation_now():
    try:
        import roster
        ps = roster.parties()
    except Exception:   # noqa: BLE001
        return "?"
    for k, v in FORMATIONS.items():
        if {kk: sorted(vv) for kk, vv in ps.items()} == {kk: sorted(vv) for kk, vv in v.items()}:
            return k
    return "other"


def orders_pending():
    return bool((_load(ORDERS, {}) or {}).get("steps"))


def _ts(t):
    return datetime.fromtimestamp(t, TZ).strftime("%Y-%m-%d %H:%M:%S")


def _epoch(s):
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=TZ).timestamp()


def _weight(t_end, now):
    return 0.5 ** ((now - t_end) / HALF_LIFE)


def arm_rates(state, now):
    """各打法的效率估计：{arm: {"rate", "measured", "raw_h", "prior"}}。
    实测够 MIN_DATA 人·小时的用实测（按时间衰减加权）；不够的用这个编成的历史时代效率 × EXPLORE_BONUS
    （乐观一点，好让没试过的打法有机会被试一段），连历史也没有的是 None。"""
    acc = {a: [0.0, 0.0, 0.0] for a in ARMS}            # 加权击杀当量、加权人·小时、实际人·小时
    for s in state.get("segments", []):
        a = (s["formation"], s["activity"])
        if a in acc and s.get("h", 0) > 0:
            w = _weight(s["t1"], now)
            acc[a][0] += s["keq"] * w
            acc[a][1] += s["h"] * w
            acc[a][2] += s["h"]
    out = {}
    for a, (k, h, raw) in acc.items():
        measured = k / h if h > 0 else None
        if raw >= MIN_DATA:
            out[a] = {"rate": measured, "measured": measured, "raw_h": raw, "prior": False}
        else:
            pr = (state.get("prior", {}).get(a[0]) or {}).get("rate")
            out[a] = {"rate": pr * EXPLORE_BONUS if pr else None, "measured": measured, "raw_h": raw, "prior": True}
    return out


def choose(rates, cur, can_switch_formation):
    """下一段用哪种打法和原因：估计效率最高的（实测，或没试够时的乐观估计）；一样高时留在现在的。"""
    allowed = [a for a in ARMS if (can_switch_formation or a[0] == cur[0]) and rates[a]["rate"] is not None]
    if not allowed:
        return cur, "还没有数据"
    best = max(allowed, key=lambda a: (rates[a]["rate"], a == cur))
    r = rates[best]
    how = (f"实测 {r['rate']:.1f}" if not r["prior"] else
           f"还没试够（{r['raw_h']:.1f} 人·小时），按这个编成历史效率估 {r['rate']:.1f}")
    if best == cur:
        return cur, f"「{label(cur)}」估计效率最高（{how}），继续"
    c = rates.get(cur) or {}
    return best, (f"换成「{label(best)}」：{how}，高于现在的「{label(cur)}」"
                  f"{('实测 ' if not c.get('prior') else '估 ') + format(c.get('rate') or 0, '.1f')}（击杀当量 / 人·小时）")


def label(a):
    f, act = a
    return ("全队 5 人" if f == "5" else "3 人 + 2 人两队") + " · " + ("做任务" if act == "quest" else "刷怪")


def _quest_xp_share(hours=3):
    """近 hours 小时任务奖励经验占全队经验的比例（run.log 交任务行里的 reward.xp）。"""
    import re
    cut = time.time() - hours * 3600
    tot = 0
    try:
        with open(LOG, encoding="utf-8", errors="replace") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 6_000_000))
            lines = f.readlines()
    except OSError:
        return 0
    d0 = datetime.now(TZ).replace(hour=0, minute=0, second=0, microsecond=0)
    day0 = d0.timestamp()
    later, day = None, day0
    for ln in reversed(lines):
        m = re.match(r"\[(\d\d):(\d\d):(\d\d)\]\[a\d\] 交任务 \[.*'ok': True.*'reward': \{[^}]*'xp': (\d+)", ln)
        mt = re.match(r"\[(\d\d):(\d\d):(\d\d)\]", ln)
        if not mt:
            continue
        t = int(mt[1]) * 3600 + int(mt[2]) * 60 + int(mt[3])
        if later is not None and t > later + 3600:
            day -= 86400
        later = t
        if day + t < cut:
            break
        if m:
            tot += int(m[4])
    return tot


def evaluate(now=None, apply=True):
    """算 KR、更新段记录、做决定，写 okr.json。apply=False 只算不换（测试 / 手动看）。"""
    now = now or time.time()
    st = _load(STATE, {})
    cur_f = formation_now()
    out = _load(OUT, {})
    cur_a = out.get("activity") or "quest"
    seg = st.get("current")
    if not seg or seg.get("formation") != cur_f or seg.get("activity") != cur_a:
        if seg:                                            # 编成被别人改了（手动 / 合队）：收尾旧段，开新段
            _close(st, seg, now)
        seg = st["current"] = {"formation": cur_f, "activity": cur_a, "t0": now}
    if "prior" not in st:                                   # 历史时代的效率（只算一次）
        st["prior"] = {}
        for f, a, b in ERAS:
            g = gains(a, b)
            k, h, _x = _sum(g)
            if h > 0:
                st["prior"][f] = {"rate": round(k / h, 2), "h": round(h, 1), "from": a, "to": b or _ts(now)}
    # 段内效率（从段开始到现在）
    g_seg = gains(_ts(seg["t0"]))
    k_seg, h_seg, x_seg = _sum(g_seg)
    seg_rate = k_seg / h_seg if h_seg > 0 else None
    # KR
    g3 = gains(_ts(now - 3 * 3600))
    k3, h3, x3 = _sum(g3)
    base = (st["prior"].get("5") or {}).get("rate")
    target = round(base * TARGET_X, 2) if base else None
    rate3 = k3 / h3 if h3 > 0 else None
    eta = {}
    for n, v in g3.items():
        per_h = v["xp"] / v["h"] if v["h"] > 0 else 0
        need = max(0, (v["next"] or 0) - (v["cur"] or 0))
        eta[n] = {"level": v["level"], "need": need, "xp_h": round(per_h), "hours": round(need / per_h, 1) if per_h > 0 else None}
    qxp = _quest_xp_share(3)
    # 决定
    seg_age = now - seg["t0"]
    rates = arm_rates({"segments": st.get("segments", []) + ([{**seg, "t1": now, "keq": k_seg, "h": h_seg}]
                                                             if h_seg > 0 else []), "prior": st.get("prior", {})}, now)
    hold = None
    pin = _load(PIN, None)
    if pin and (pin.get("formation"), pin.get("activity")) in ARMS:
        hold = f"用户指定打法「{label((pin['formation'], pin['activity']))}」（bot/okr_pin.json：{pin.get('why', '')}），只记录效率，不自动切换"
    elif orders_pending():
        hold = "orders.json 还有用户指令（副本 / 护送 / 指定任务），按指令来，不切换打法"
    elif cur_f not in FORMATIONS:
        hold = f"现在的编成不是可选的两种（{cur_f}），不自动切换"
    elif seg_age < MIN_SEG:
        hold = f"这一段「{label((cur_f, cur_a))}」才跑了 {round(seg_age / 60)} 分钟（至少 {MIN_SEG // 60} 分钟再比）"
    can_f = now - st.get("last_formation_switch", 0) >= SWITCH_COOLDOWN
    nxt, why = choose(rates, (cur_f, cur_a), can_f)
    if hold:
        nxt, why = (cur_f, cur_a), hold
    action = None
    if apply and nxt != (cur_f, cur_a):
        _close(st, seg, now, k_seg, h_seg, x_seg)
        if nxt[0] != cur_f:
            action = _switch_formation(nxt[0], why)
            st["last_formation_switch"] = now
        st["current"] = {"formation": nxt[0], "activity": nxt[1], "t0": now}
        cur_f, cur_a = nxt
    out = {
        "t": _ts(now),
        "objective": "团队经验获取效率最大化：全队每小时经验越多越好，升级最快",
        "formation": cur_f, "activity": cur_a, "label": label((cur_f, cur_a)),
        "why": why, "action": action,
        "krs": [
            {"id": "KR1", "name": "近 3 小时每人每小时击杀当量", "value": round(rate3, 2) if rate3 else None,
             "target": target, "baseline": base, "xp_h_team": round(x3 / 3) if h3 else 0,
             "note": "击杀当量 = 经验 ÷ 同级怪单杀经验（45 + 5 × 等级）；基线 = 5 人队时代平均"},
            {"id": "KR2", "name": "按近 3 小时速度升到下一级", "chars": eta},
            {"id": "KR3", "name": "近 3 小时任务经验占比", "quest_xp": qxp, "team_xp": x3,
             "share": round(qxp / x3, 2) if x3 else None},
        ],
        "segment": {"since": _ts(st["current"]["t0"]), "rate": round(seg_rate, 2) if seg_rate else None,
                    "char_hours": round(h_seg, 1)},
        "arms": [{"formation": a[0], "activity": a[1], "label": label(a),
                  "rate": round(r["rate"], 2) if r["rate"] is not None else None,
                  "measured": round(r["measured"], 2) if r["measured"] is not None else None,
                  "char_hours": round(r["raw_h"], 1), "estimated": r["prior"]} for a, r in rates.items()],
        "prior": st.get("prior"),
        "rules": {"min_segment_min": MIN_SEG // 60, "min_data_char_h": MIN_DATA, "half_life_h": HALF_LIFE // 3600,
                  "formation_cooldown_h": SWITCH_COOLDOWN // 3600},
    }
    if apply:
        _save(STATE, st)
        _save(OUT, out)
    return out


def _close(st, seg, now, k=None, h=None, x=None):
    if k is None:
        g = gains(_ts(seg["t0"]), _ts(now))
        k, h, x = _sum(g)
    if h and h > 0:
        st.setdefault("segments", []).append({"formation": seg["formation"], "activity": seg["activity"],
                                              "t0": seg["t0"], "t1": now, "keq": round(k, 2), "h": round(h, 2),
                                              "xp": x})
        st["segments"] = st["segments"][-200:]


def _switch_formation(f, why):
    import roster
    roster.save({k: list(v) for k, v in FORMATIONS[f].items()}, f"{datetime.now(TZ).strftime('%m-%d %H:%M')} 经验 OKR：{why}")
    r = subprocess.run(["systemctl", "--user", "restart", "wow-bot"], capture_output=True, text=True, timeout=60)
    return f"编成改为「{f}」，重启 wow-bot（{'成功' if r.returncode == 0 else '失败：' + (r.stderr or '')[:120]}）"


# ---------------- brain 读 ----------------
_cache = {"t": 0, "v": None}


def activity(party=None):
    """brain.leader_tick 用：当前活动（"quest" / "grind"），60 秒缓存；文件没有时按做任务。"""
    if time.time() - _cache["t"] > 60:
        _cache["t"] = time.time()
        _cache["v"] = (_load(OUT, {}) or {}).get("activity") or "quest"
    return _cache["v"]


if __name__ == "__main__":
    import sys
    sys.path.insert(0, HERE)
    print(json.dumps(evaluate(apply="--apply" in sys.argv), ensure_ascii=False, indent=1))
