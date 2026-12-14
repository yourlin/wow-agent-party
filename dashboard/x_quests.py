"""任务 tab: every character's quest log, per-objective progress, and which teammates share each quest.

Data: the poller's quest_log (data[n]["quests"], refreshed about once a minute) plus static facts from the
local world DB (data/classic.db, read-only): quest giver / turn-in NPC names and the suggested group size.
"""
import json
import re
import os
import sqlite3
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(os.path.dirname(HERE), "data", "classic.db")
try:   # 任务探索点（bot/quest_triggers.json，从 AreaTrigger.dbc 导出）
    _TRIGGERS = json.load(open(os.path.join(os.path.dirname(HERE), "bot", "quest_triggers.json")))
except (OSError, ValueError):
    _TRIGGERS = {}
PARTIES = [("A", 1, [1, 3, 4]), ("B", 2, [2, 5])]
_META = {}          # quest id -> {"g": giver, "e": ender, "sp": suggested players, "ty": type, "z": zone} (static)
_FAIL = {"t": 0.0}
_ZONES = {}         # 区域：攻略 guide/data/quests.json 的 zone；攻略里没有的，用世界库 ZoneOrSort 对上攻略里同一个区域 id 的名字


def _zone_maps():
    if not _ZONES:
        try:
            g = json.load(open(os.path.join(os.path.dirname(HERE), "guide", "data", "quests.json"), encoding="utf-8"))
            g = g.items() if isinstance(g, dict) else ((x.get("id"), x) for x in g)
            _ZONES["q"] = {int(k): v.get("zone") for k, v in g if isinstance(v, dict) and v.get("zone")}
        except (OSError, ValueError):
            _ZONES["q"] = {}
        _ZONES["id"] = {}
    return _ZONES["q"], _ZONES["id"]


def _focus_ids(chars=()):
    """各小队 bot 当前的目标任务：bot/party_<键>.json 的 focus（Party.save 每分钟写一次，队长在长途行程里时会晚几分钟），
    再看 run.log 最近一条「当前目标任务: [X]」（按任务名对上 id）。"""
    out = []
    for k in "ABCDEFGH":
        p = os.path.join(os.path.dirname(HERE), "bot", f"party_{k}.json")
        try:
            f = json.load(open(p, encoding="utf-8")).get("focus")
        except (OSError, ValueError):
            continue
        if f:
            out.append(f)
    try:
        with open(RUNLOG, "rb") as fh:
            fh.seek(0, 2)
            fh.seek(max(0, fh.tell() - 300_000))
            hits = re.findall(r"当前目标任务: \[([^\]]+)\]", fh.read().decode("utf-8", "replace"))
        if hits:
            ids = {q["id"] for c in chars for q in c["q"] if q["t"] == hits[-1]}
            out = sorted(ids) if ids else out
    except OSError:
        pass
    return out


def _npc_names(db, table, qid):
    rows = db.execute(f"SELECT DISTINCT ct.Name FROM {table} r JOIN creature_template ct ON ct.Entry = r.id "
                      "WHERE r.quest = ? LIMIT 3", (qid,)).fetchall()
    return [r[0] for r in rows if r[0]]


def _meta(ids):
    todo = [i for i in ids if i not in _META]
    if not todo or time.time() - _FAIL["t"] < 300 or not os.path.exists(DB):
        return
    try:
        db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=2)
        try:
            qz, zid = _zone_maps()
            for qid in todo:
                row = db.execute("SELECT SuggestedPlayers, Type, ZoneOrSort, RequiredClasses FROM quest_template WHERE entry = ?",
                                 (qid,)).fetchone()
                m = {"g": _npc_names(db, "creature_questrelation", qid),
                     "e": _npc_names(db, "creature_involvedrelation", qid)}
                if not m["e"]:
                    m["e"] = [r[0] for r in db.execute(
                        "SELECT DISTINCT gt.name FROM gameobject_involvedrelation r JOIN gameobject_template gt "
                        "ON gt.entry = r.id WHERE r.quest = ? LIMIT 2", (qid,)).fetchall() if r[0]]
                if row:
                    m["sp"], m["ty"] = row[0] or 0, row[1] or 0
                    # 用户 2026-11-29「任务面板里要标记哪个任务是职业任务」：RequiredClasses 位掩码，或任务区域是职业分类（ZoneOrSort 负数的职业 sort）
                    _rc = int(row[3] or 0)
                    _cls = [n for b, n in ((1, "战士"), (2, "圣骑士"), (4, "猎人"), (8, "潜行者"), (16, "牧师"),
                                           (64, "萨满"), (128, "法师"), (256, "术士"), (1024, "德鲁伊")) if _rc & b]
                    if _cls and len(_cls) <= 3:
                        m["cl"] = "/".join(_cls)
                    zs = row[2] or 0
                    if zs > 0 and not zid and qz:          # 区域 id → 名字：攻略里有区域名的任务反查一次
                        for q2, z2 in db.execute("SELECT entry, ZoneOrSort FROM quest_template WHERE ZoneOrSort > 0"):
                            if q2 in qz:
                                zid.setdefault(z2, qz[q2])
                    m["z"] = qz.get(qid) or (zid.get(zs) if zs > 0 else None)
                _META[qid] = m
        finally:
            db.close()
    except Exception:  # noqa: BLE001
        _FAIL["t"] = time.time()


def _done_ids(name):
    try:
        import portal_score as _PS
        return _PS.quests_done(name)
    except Exception:   # noqa: BLE001
        return []


def _guide_facts(ids):
    """已交任务的名字 / 等级 / 区域（不在任务日志里了，从攻略取）：{id: {"t", "lv", "z"}}。"""
    try:
        g = _GUIDE.get("g")
        if g is None:
            raw = json.load(open(os.path.join(os.path.dirname(HERE), "guide", "data", "quests.json"), encoding="utf-8"))
            raw = raw.items() if isinstance(raw, dict) else ((x.get("id"), x) for x in raw)
            g = _GUIDE["g"] = {int(k): v for k, v in raw if isinstance(v, dict)}
    except (OSError, ValueError):
        g = {}
    out = {str(i): {"t": (g.get(i) or {}).get("name") or f"#{i}", "lv": (g.get(i) or {}).get("level") or 0,
                    "z": (g.get(i) or {}).get("zone")} for i in ids}
    # 用户 2026-12-14「这几个任务怎么看不到」：攻略 quests.json 里没有的任务（暴风城的 350 / 386 / 393 / 2745 / 2746 等）
    # 只剩「[?]#2746」。没名字的从 classic.db quest_template 取 Title / QuestLevel，区域用 _meta 已查到的
    miss = [i for i in ids if out[str(i)]["t"] == f"#{i}" or not out[str(i)]["lv"]]
    if miss and os.path.exists(DB):
        try:
            db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True, timeout=2)
            try:
                for i in miss:
                    row = db.execute("SELECT Title, QuestLevel FROM quest_template WHERE entry = ?", (i,)).fetchone()
                    if not row:
                        continue
                    o = out[str(i)]
                    if o["t"] == f"#{i}" and row[0]:
                        o["t"] = row[0]
                    if not o["lv"] and row[1] and row[1] > 0:
                        o["lv"] = row[1]
                    if not o["z"]:
                        o["z"] = (_META.get(i) or {}).get("z")
            finally:
                db.close()
        except sqlite3.Error:
            pass
    return out


_GUIDE = {}
_CLASS_ID = {"warrior": 1, "paladin": 2, "hunter": 3, "rogue": 4, "priest": 5, "shaman": 7, "mage": 8, "warlock": 9, "druid": 11}


def _zone_progress(chars):
    """用户 2026-11-23「每个角色都要显示区域任务进度，例如：西部荒野 4/23」：{角色名: {区域: [已交, 总数]}}。
    总数 = 攻略里这个区域、这个角色的种族和职业能接的任务（required_races / required_classes 位掩码）。"""
    _guide_facts([])
    g = _GUIDE.get("g") or {}
    try:
        import sys
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), "bot"))
        from stats import RACE_ID
    except Exception:   # noqa: BLE001
        RACE_ID = {}
    out = {}
    for c in chars:
        rid, cid = RACE_ID.get(c["name"]), _CLASS_ID.get(str(c.get("cls")).lower())
        done = set(c.get("dn") or [])
        zp = {}
        for qid, q in g.items():
            z = q.get("zone")
            if not z:
                continue
            rr, rc = int(q.get("required_races") or 0), int(q.get("required_classes") or 0)
            if (rr and rid and not rr & (1 << (rid - 1))) or (rc and cid and not rc & (1 << (cid - 1))):
                continue
            e = zp.setdefault(z, [0, 0])
            e[1] += 1
            if qid in done:
                e[0] += 1
        out[c["name"]] = zp
    return out


def _done_count(name):
    try:
        import portal_score as _PS
        return len(_PS.quests_done(name))
    except Exception:   # noqa: BLE001
        return None


def collect(data):
    out = _collect(data)
    try:
        out["hourly"] = _hourly()
    except Exception as e:   # noqa: BLE001
        out["hourly"] = {"error": f"{type(e).__name__}: {str(e)[:120]}"}
    return out


# ---------------- 每小时交任务数和任务经验（用户 2026-11-23） ----------------
# run.log 的「交任务 [X] → NPC: {'id': 任务, 'level': 角色等级, 'ok': True, ...}」行；日志只有时分秒，从文件尾往前推日期。
# 经验按服务器公式 Quest::XPValue 算（RewMoneyMaxLevel / 0.6，角色比任务高 6–9 级依次 ×0.8/0.6/0.4/0.2，再高 ×0.1），
# 倍率按 1（workshop 服是 1 倍经验）。日志里返回值被截在 150 字，经验字段常看不到，所以不从日志读。
RUNLOG = os.path.join(os.path.dirname(HERE), "bot", "run.log")
_TURN = re.compile(r"^\[(\d\d):(\d\d):(\d\d)\]\[a(\d)\] 交任务 \[(.*?)\] → [^:]*: \{'id': (\d+), 'level': (\d+),.*'ok': True")
_HC = {"t": 0.0, "out": None}
_QXP = {}
HOURS = 24


def _qxp(qid, plv):
    if qid not in _QXP:
        try:
            db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
            r = db.execute("SELECT QuestLevel, RewMoneyMaxLevel FROM quest_template WHERE entry = ?", (qid,)).fetchone()
            db.close()
        except Exception:   # noqa: BLE001
            r = None
        _QXP[qid] = r or (0, 0)
        if len(_QXP) > 3000:
            _QXP.clear()
    ql, mm = _QXP.get(qid, (0, 0))
    if not mm or not ql:
        return 0
    full = mm / 0.6 if ql <= 60 else mm / 6.0
    gap = plv - ql
    f = 1.0 if gap <= 5 else {6: .8, 7: .6, 8: .4, 9: .2}.get(gap, .1)
    return int(-(-full * f // 1))


def _hourly():
    if _HC["out"] and time.time() - _HC["t"] < 60:
        return _HC["out"]
    try:
        size = os.path.getsize(RUNLOG)
        with open(RUNLOG, "rb") as f:
            f.seek(max(0, size - 12_000_000))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        return {"error": "run.log 不存在"}
    now = time.time()
    bj = time.gmtime(now + 8 * 3600)
    sod_now = bj.tm_hour * 3600 + bj.tm_min * 60 + bj.tm_sec
    hour0 = now - (bj.tm_min * 60 + bj.tm_sec)            # 当前整点（北京时间）
    start = hour0 - (HOURS - 1) * 3600
    day, nxt = 0, None
    rows = []
    for i in range(len(lines) - 1, -1, -1):
        ln = lines[i]
        if len(ln) > 9 and ln[0] == "[" and ln[3] == ":" and ln[6] == ":":
            try:
                s = int(ln[1:3]) * 3600 + int(ln[4:6]) * 60 + int(ln[7:9])
            except ValueError:
                continue
            if nxt is not None and s > nxt + 3 * 3600:
                day += 1
            nxt = s
            t = now - (sod_now - s + day * 86400)
            if t < start:
                break
            if "交任务 [" in ln:
                m = _TURN.match(ln)
                if m:
                    rows.append((t, int(m[4]), m[5], int(m[6]), int(m[7])))
    seen = set()
    bins = [{"t": int(start + k * 3600), "n": 0, "xp": 0, "by": {}} for k in range(HOURS)]
    for t, a, title, qid, plv in rows:
        if (a, qid) in seen:                                # 同一条有时打印两遍
            continue
        seen.add((a, qid))
        k = int((t - start) // 3600)
        if not 0 <= k < HOURS:
            continue
        xp = _qxp(qid, plv)
        b = bins[k]
        b["n"] += 1
        b["xp"] += xp
        w = b["by"].setdefault(str(a), [0, 0])
        w[0] += 1
        w[1] += xp
    out = {"bins": bins, "total_n": sum(b["n"] for b in bins), "total_xp": sum(b["xp"] for b in bins)}
    _HC.update(t=time.time(), out=out)
    return out


# 用户 2026-12-14「小队观察里的任务日志，我想看时间倒排序的完成任务的列表」：从 run.log 的「交任务 [...] ... 'ok': True」行
# 取每个角色每个任务的交付时间（北京时间）和奖励经验。日期取「== 日期 YYYY-MM-DD」行；两行之间时间倒退 >3 小时算过了午夜。
# 第一条日期行之前的行先按「过了几次午夜」记相对天数，见到日期行再倒推。增量读：只读上次之后新写的部分（文件变小就重读）。
_DT = {"off": 0, "date": None, "prev": None, "pend": [], "rows": {}, "roll": 0}
_TURN_XP = re.compile(r"'reward': \{.*?'xp': (\d+)")


def _day(date, k):
    return time.strftime("%Y-%m-%d", time.gmtime(time.mktime(time.strptime(date, "%Y-%m-%d")) + k * 86400 - time.timezone))


def _done_times():
    """{角色号: {任务 id: [北京时间 'YYYY-MM-DD HH:MM:SS', 奖励经验]}}，同一任务取最后一次。出错返回已有结果。"""
    try:
        size = os.path.getsize(RUNLOG)
    except OSError:
        return _DT["rows"]
    if size < _DT["off"]:
        _DT.update(off=0, date=None, prev=None, pend=[], rows={}, roll=0)
    if size == _DT["off"]:
        return _DT["rows"]
    with open(RUNLOG, "rb") as f:
        f.seek(_DT["off"])
        buf = f.read()
    cut = buf.rfind(b"\n") + 1                       # 最后半行留到下次
    _DT["off"] += cut
    for raw in buf[:cut].split(b"\n"):
        if raw.startswith("== 日期 ".encode()):
            d = raw.decode("utf-8", "replace")[6:16]
            if _DT["date"] is None and _DT["pend"]:
                roll0 = _DT["roll"]
                for a, qid, hms, roll, xp in _DT["pend"]:
                    _DT["rows"].setdefault(a, {})[qid] = [f"{_day(d, roll - roll0)} {hms}", xp]
                _DT["pend"] = []
            _DT["date"], _DT["prev"] = d, None
            continue
        if len(raw) < 10 or raw[:1] != b"[" or raw[3:4] != b":" or raw[6:7] != b":":
            continue
        try:
            s = int(raw[1:3]) * 3600 + int(raw[4:6]) * 60 + int(raw[7:9])
        except ValueError:
            continue
        if _DT["prev"] is not None and s < _DT["prev"] - 3 * 3600:
            _DT["roll"] += 1
            if _DT["date"]:
                _DT["date"] = _day(_DT["date"], 1)
        _DT["prev"] = s
        if "交任务 [".encode() not in raw:
            continue
        ln = raw.decode("utf-8", "replace")
        m = _TURN.match(ln)
        if not m:
            continue
        a, qid, hms = m[4], int(m[6]), ln[1:9]
        xm = _TURN_XP.search(ln)
        xp = int(xm[1]) if xm else 0
        if _DT["date"]:
            _DT["rows"].setdefault(a, {})[qid] = [f"{_DT['date']} {hms}", xp]
        else:
            _DT["pend"].append((a, qid, hms, _DT["roll"], xp))
    return _DT["rows"]


def _collect(data):
    chars, ids = [], set()
    try:
        dts = _done_times()
    except Exception:   # noqa: BLE001 — 交付时间只是附加信息，读不出来不影响任务日志
        dts = {}
    for n in sorted(data, key=lambda k: int(k) if str(k).isdigit() else 99):
        d = data[n] or {}
        st = d.get("status") or {}
        qs = []
        for q in d.get("quests") or []:
            if not isinstance(q, dict) or q.get("id") is None:
                continue
            ids.add(q["id"])
            obs = [[o.get("name") or o.get("text") or "?", o.get("have", 0) or 0, o.get("need", 0) or 0,
                    1 if o.get("done") or (o.get("need") and (o.get("have") or 0) >= o.get("need")) else 0,
                    (o.get("type") or "")[:1]]
                   for o in q.get("objectives_progress") or [] if isinstance(o, dict)]
            if str(q["id"]) in _TRIGGERS and (q.get("status") or "incomplete") != "complete" and all(o[3] for o in obs):
                # 服务器的 objectives_progress 不列「探索」目标：其他目标都满了还没完成，就是差探索，补一条 0/1
                m = re.search(r"Explore ((?:the )?[^,.]+?)(?:,| and |\.|$)", q.get("objectives") or "")
                place = m.group(1) if m else ""
                place = place[:1].upper() + place[1:]
                # 「Explore · 地点」：中文界面里 Explore 和地点名各自换成中文（探索 · 玉石矿洞）
                obs.append([f"Explore · {place}" if place else "Explore", 0, 1, 0, "e"])
            qs.append({"id": q["id"], "t": q.get("title") or f"#{q['id']}", "lv": q.get("level") or 0,
                       "s": q.get("status") or "incomplete", "o": obs,
                       "x": (q.get("objectives") or "")[:240]})
        chars.append({"n": d.get("n", n), "name": d.get("name", str(n)), "cls": d.get("class", ""),
                      "lvl": st.get("level_num") or 0, "ok": bool(d.get("ok")), "q": qs,
                      # 用户 2026-11-21「任务面板我需要看到每个角色都完成了多少个任务」：bot/quests_done.json 记的已交任务
                      "done": _done_count(d.get("name", str(n))),
                      "dn": _done_ids(d.get("name", str(n))),
                      # 用户 2026-12-14：每个已交任务的交付时间和奖励经验（run.log），给「按时间」标签倒序列出
                      "dt": {str(k): v for k, v in (dts.get(str(d.get("n", n))) or {}).items()}})
    done_all = sorted({q for c in chars for q in c["dn"]} | {int(k) for c in chars for k in c.get("dt") or {}})
    _meta(sorted(ids | set(done_all)))            # 已交任务也要 NPC / 区域 / 类型（地下城）
    meta = {str(i): _META[i] for i in ids | set(done_all) if i in _META}
    return {"chars": chars, "meta": meta, "focus": _focus_ids(chars), "dq": _guide_facts(done_all),
            "zp": _zone_progress(chars),
            "parties": [{"key": k, "leader": ld, "members": m} for k, ld, m in PARTIES]}
