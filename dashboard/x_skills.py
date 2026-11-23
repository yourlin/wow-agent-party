"""技能释放 tab（用户 2026-11-20：Decider 收集了战斗里的出手记录，却没有视图）。

数据（只读）：
  bot/combat_decisions.jsonl  bot/decisions.py 每场战斗约每秒一条 tick：自己的血量 / 资源、目标、周围的怪、
                              当时法术书里每个技能能不能放（冷却好了 / 资源够），以及这一秒实际发出的动作 acts
                              （cast 带 spell 和原因 why：rotation 技能循环 / heal / cc / interrupt / taunt / buff …）。
  bot/run.log                 服务器回报的施法失败「evt: cast failed: X (code N …)」。
每个角色给出：战斗数、出手次数、每场出手、每个技能放了几次（按原因）、「有技能能放却只平砍」的秒数占比、
平均资源、施法失败按原因计数。窗口：最近 1 / 6 / 12 / 24 小时、今天。文件按大小增量读，1 分钟最多算一次。
"""
import collections
import datetime as dt
import json
import os
import re
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CD = os.path.join(ROOT, "bot", "combat_decisions.jsonl")
RUNLOG = os.path.join(ROOT, "bot", "run.log")
CST = dt.timezone(dt.timedelta(hours=8))
NAMES = {1: "Linyeshone", 2: "Linyeshtwo", 3: "Linyeshthree", 4: "Linyeshfour", 5: "Linyeshfive"}
CLS = {"Linyeshone": "paladin", "Linyeshtwo": "warrior", "Linyeshthree": "rogue", "Linyeshfour": "priest", "Linyeshfive": "mage"}
DMG = ("damage",)
_state = {"pos": 0, "ticks": collections.deque(maxlen=200_000), "t": 0.0, "out": None, "size": -1}
_FAIL = re.compile(r"^\[(\d\d):(\d\d):(\d\d)\]\[a(\d)\] evt: cast failed: (.+?) \((?:code (\d+) ?([A-Z_]*)[^)]*|([^)]+))\)")
try:   # 服务器施法失败码 → 名字（旧版服务器事件里只有数字）
    _CODE_NAME = {k: "SPELL_FAILED_" + v["name"] for k, v in
                  json.load(open(os.path.join(ROOT, "bot", "spell_fail_codes.json"), encoding="utf-8")).items()
                  if isinstance(v, dict) and v.get("name")}
except (OSError, ValueError):
    _CODE_NAME = {}
# 卡片窄，失败原因用中文短名 + 码（悬停/日志里还是原文）
_CODE_ZH = {"0": "战斗中不能用", "19": "已死亡", "26": "主手没武器/坏了", "34": "目标免疫", "40": "物品冷却中",
            "57": "卡在骑乘状态", "58": "飞行中", "62": "坐着不能施法", "70": "没有连击点", "92": "缺材料",
            "94": "要靠近火堆等", "119": "物品已达上限", "122": "采集失败", "141": "被控制（昏迷/沉默等）"}
_REASON_ZH = {"interrupted": "读条被打断", "cooldown": "冷却中", "out_of_range": "距离太远", "no_power": "法力/能量不够",
              "bad_target": "目标不对", "facing": "没面向目标", "line_of_sight": "视线被挡", "you are disarmed": "被缴械"}


def _reason(code):
    zh = _CODE_ZH.get(code) or _CODE_NAME.get(code, "").replace("SPELL_FAILED_", "").lower()
    return f"{zh}（{code}）" if zh else f"code {code}"


def _ep(s):
    try:
        return dt.datetime.strptime(s, "%Y-%m-%d %H:%M:%S").replace(tzinfo=CST).timestamp()
    except (TypeError, ValueError):
        return None


def _read_ticks():
    try:
        size = os.path.getsize(CD)
    except OSError:
        return
    if size < _state["pos"]:
        _state["pos"] = 0
        _state["ticks"].clear()
    if _state["pos"] == 0 and size > 40_000_000:
        _state["pos"] = size - 40_000_000
    with open(CD, "rb") as f:
        f.seek(_state["pos"])
        if _state["pos"]:
            f.readline()
        for raw in f:
            if not raw.endswith(b"\n"):
                break
            try:
                d = json.loads(raw)
            except ValueError:
                continue
            if d.get("kind") != "tick":
                continue
            t = _ep(d.get("ts"))
            if not t:
                continue
            me = d.get("me") or {}
            casts = [(a.get("spell"), a.get("why")) for a in d.get("acts") or [] if a.get("tool") == "cast" and a.get("spell")]
            # 有伤害技能能放（冷却好、资源够、射程内由 bot 再判断）却这一秒没放任何技能
            ready = [s[0] for s in d.get("spells") or [] if isinstance(s, list) and len(s) >= 7
                     and any(x in (s[2] or []) for x in DMG) and s[5] and s[6]]
            _state["ticks"].append((t, d.get("name"), d.get("fight"), me.get("power_type"), me.get("power"),
                                    tuple(casts), bool(ready) and not casts, d.get("t") or 0))
        _state["pos"] = f.tell()


def _fails(since):
    """run.log 尾部 40 MB 里的施法失败：{角色: {原因: 次数}}，{角色: {技能: 次数}}。
    用户 2026-11-24 要看 12 / 24 小时：原来只读尾部 6 MB，只覆盖约 2.5 小时，6 小时窗口的失败数也少算了。"""
    out, by_sp = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    try:
        size = os.path.getsize(RUNLOG)
        with open(RUNLOG, "rb") as f:
            f.seek(max(0, size - 40_000_000))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return {}, {}, {}
    now = time.time()
    bj = time.gmtime(now + 8 * 3600)
    sod_now = bj.tm_hour * 3600 + bj.tm_min * 60 + bj.tm_sec
    # run.log 每行只有时分秒，跨了好几天。从文件尾往前推日期：时间往回跳 3 小时以上就是前一天
    # （原来按一天取模，把前几天同一时刻的失败也算进了「最近 6 小时 / 今天」）
    days, day, nxt = [0] * len(lines), 0, None
    for i in range(len(lines) - 1, -1, -1):
        ln = lines[i]
        if len(ln) > 9 and ln[0] == "[" and ln[3] == ":" and ln[6] == ":":
            try:
                s = int(ln[1:3]) * 3600 + int(ln[4:6]) * 60 + int(ln[7:9])
            except ValueError:
                s = None
            if s is not None:
                if nxt is not None and s > nxt + 3 * 3600:
                    day += 1
                nxt = s
        days[i] = day
    seen = set()
    for i, ln in enumerate(lines):
        m = _FAIL.match(ln)
        if not m:
            continue
        sod = int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3])
        age = sod_now - sod + days[i] * 86400
        if now - age < since or ln in seen:
            continue                                     # 同一条事件常被打印两遍
        seen.add(ln)
        nm = NAMES.get(int(m[4]))
        reason = (_reason(m[6]) if m[6] else _REASON_ZH.get((m[8] or "").strip(), (m[8] or "").strip())) or "?"
        out[nm][reason] += 1
        by_sp[nm][m[5]] += 1
    tot = {k: sum(v.values()) for k, v in out.items()}
    return ({k: dict(v.most_common(8)) for k, v in out.items()}, {k: dict(v.most_common(8)) for k, v in by_sp.items()}, tot)


def _join_lag(since):
    """用户 2026-11-21：进战延迟。bot/joinlag.py 写的 join_lag.jsonl：50 码内的队友先进战后，自己隔了多久才进战。
    返回 {角色: {n, first, med, p90, max, missed}}：n 是队友先进战的场次（自己最先的单独算 first），
    med / p90 只算跟上了的场次，missed 是队友打完了自己都没进战的场次。"""
    p = os.path.join(ROOT, "bot", "join_lag.jsonl")
    out = {}
    try:
        lines = open(p, encoding="utf-8").readlines()[-20000:]
    except OSError:
        return out
    acc = collections.defaultdict(lambda: {"lags": [], "first": 0, "missed": 0, "split": 0})
    for ln in lines:
        try:
            r = json.loads(ln)
            t = _ep(r["ts"])
        except Exception:   # noqa: BLE001
            continue
        if t is None or t < since:
            continue
        a = acc[r["name"]]
        if r.get("split"):
            a["split"] += 1                       # 分头打怪：各打各的，不算延迟 / 没跟上
        elif r.get("first") == r["name"]:
            a["first"] += 1
        elif r.get("missed"):
            a["missed"] += 1
        else:
            a["lags"].append(float(r.get("lag") or 0))
    for nm, a in acc.items():
        L = sorted(a["lags"])
        out[nm] = {"n": len(L) + a["missed"], "first": a["first"], "missed": a["missed"], "split": a["split"],
                   "med": round(L[len(L) // 2], 1) if L else None,
                   "p90": round(L[min(len(L) - 1, int(len(L) * 0.9))], 1) if L else None,
                   "max": round(L[-1], 1) if L else None}
    return out


def collect(data):
    now = time.time()
    try:
        size = os.path.getsize(CD)
    except OSError:
        return {"error": "bot/combat_decisions.jsonl 不存在"}
    if _state["out"] and now - _state["t"] < 60 and size == _state["size"]:
        return _state["out"]
    _read_ticks()
    d0 = dt.datetime.fromtimestamp(now, CST).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    wins = {"1h": now - 3600, "6h": now - 6 * 3600, "12h": now - 12 * 3600, "24h": now - 24 * 3600, "today": d0}
    out = {"windows": {}, "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
           "first": None}
    if _state["ticks"]:
        out["first"] = dt.datetime.fromtimestamp(_state["ticks"][0][0], CST).strftime("%Y-%m-%d %H:%M")
    for w, since in wins.items():
        ch = {}
        for t, nm, fight, ptype, pw, casts, idle, ft in _state["ticks"]:
            if t < since or not nm:
                continue
            x = ch.setdefault(nm, {"cls": CLS.get(nm), "ticks": 0, "fights": set(), "casts": 0, "idle": 0,
                                   "spells": collections.Counter(), "why": collections.Counter(), "pw": 0.0,
                                   "ptype": ptype, "by_spell_why": collections.defaultdict(collections.Counter),
                                   "span": {}})
            sp0 = x["span"].get(fight)                  # 这场战斗里 tick 的 t（开打后秒数）范围 → 真实战斗时长
            x["span"][fight] = (min(sp0[0], ft), max(sp0[1], ft)) if sp0 else (ft, ft)
            x["ticks"] += 1
            x["fights"].add(fight)
            x["pw"] += pw or 0
            x["idle"] += 1 if idle else 0
            for sp, why in casts:
                x["casts"] += 1
                x["spells"][sp] += 1
                x["why"][why or "?"] += 1
                x["by_spell_why"][sp][why or "?"] += 1
        fails, fail_sp, fail_n = _fails(since)
        jl = _join_lag(since)
        res = {}
        for nm, x in ch.items():
            nf = len(x["fights"])
            csec = sum(b - a + 1 for a, b in x["span"].values()) or x["ticks"]   # 战斗秒数（tick 不是每秒都有）
            res[nm] = {"cls": x["cls"], "fights": nf, "secs": x["ticks"], "casts": x["casts"],
                       "per_fight": round(x["casts"] / nf, 1) if nf else 0,
                       # 用户 2026-11-24「施法频率应该显示释放成功的频率，还有失败的频率」：战斗中每分钟成功 / 失败次数。
                       # 出手 = combat_decisions 里发出的 cast；失败 = 服务器回报的 cast failed（run.log）；成功 = 出手 − 失败
                       "ok_pm": round(max(0, x["casts"] - fail_n.get(nm, 0)) * 60 / csec, 1) if csec else 0,
                       "fail_pm": round(fail_n.get(nm, 0) * 60 / csec, 1) if csec else 0, "combat_s": round(csec),
                       "idle_pct": round(100 * x["idle"] / x["ticks"]) if x["ticks"] else 0,
                       "avg_power": round(x["pw"] / x["ticks"]) if x["ticks"] else None, "ptype": x["ptype"],
                       "spells": [[sp, n, dict(x["by_spell_why"][sp])] for sp, n in x["spells"].most_common(12)],
                       "why": dict(x["why"].most_common()),
                       "fails": fails.get(nm, {}), "fail_spells": fail_sp.get(nm, {}), "join": jl.get(nm)}
        out["windows"][w] = res
    _state.update(t=now, out=out, size=size)
    return out
