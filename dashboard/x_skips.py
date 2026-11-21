"""放弃的任务 tab（用户 2026-11-21：哪些任务被主动放弃了，原因是什么，是否存在 bug）。只读：

  bot/quests.py            SKIP_QUESTS：手写的全局放弃名单（原因写在名单上面的注释里）
  bot/quest_skips.json     一直完成不了、自动标记跳过的任务（brain._stall_watch 写，带原因），也可手动加
  bot/roles/party_*.py     各小队手册的 SKIP_QUESTS（原因在注释里）；当前编成里没有这个小队时名单不生效
  bot/run.log              暂时不当目标的任务（比队伍低太多、目标太远、目标位置不明），按任务合并
「是否 bug」按原因里的关键词粗判，quest_skips.json 里写了 bug 字段时以它为准。
"""
import json
import os
import re
import sqlite3
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = os.path.join(ROOT, "bot")
_cache = {"sig": None, "out": None, "t": 0}
_TEMP = re.compile(r"^\[(\d\d:\d\d):\d\d\]\[a\d\] \[([^\]]+)\]（?(\d+)?[^\]]*?(比队伍低 \d+ 级以上，[^，]*，|目标在 \d+ 码外[^，]*，|[^，]*目标位置不明，)?"
                   r".*不当目标")


def _guide_ids():
    try:
        g = json.load(open(os.path.join(ROOT, "guide", "data", "quests.json"), encoding="utf-8"))
        g = g.get("quests", g) if isinstance(g, dict) else g
        return {q.get("id") for q in g if isinstance(q, dict)}
    except (OSError, ValueError):
        return set()


def _db_quests(ids):
    out = {}
    if not ids:
        return out
    try:
        db = sqlite3.connect(f"file:{os.path.join(ROOT, 'data', 'classic.db')}?mode=ro", uri=True)
        for r in db.execute(f"SELECT entry, Title, QuestLevel FROM quest_template WHERE entry IN ({','.join('?' * len(ids))})",
                            list(ids)):
            out[r[0]] = {"title": r[1], "level": r[2]}
        db.close()
    except Exception:   # noqa: BLE001
        pass
    return out


def _comments_for(path, var="SKIP_QUESTS"):
    """读 python 文件里 SKIP_QUESTS = {...} 的 id 和它上面注释里提到这个 id 的那几行。"""
    try:
        txt = open(path, encoding="utf-8").read()
    except OSError:
        return {}
    m = re.search(rf"^{var}\s*=\s*\{{([^}}]*)\}}", txt, re.M)
    if not m:
        return {}
    ids = [int(x) for x in re.findall(r"\d+", m.group(1))]
    lines = txt[:m.start()].splitlines()[-30:]
    out = {}
    for i in ids:
        got, on = [], False
        for ln in lines:
            s = ln.strip()
            if not s.startswith("#"):
                on = False
                continue
            body = s.lstrip("#").strip()
            if re.match(rf"^{i}\b", body) or re.search(rf"[；;，]\s*{i}\s", body):
                on = True
                piece = re.split(rf"[；;]\s*(?={i}\b)", body)
                body = piece[-1]
                got.append(body)
            elif on and ln.startswith("#    "):
                got.append(body)
            elif on:
                on = False
        out[i] = re.split(r"[；;]\s*\d{2,}\s", " ".join(got))[0]
    return out


def _judge(reason, in_guide, manual=None):
    if manual:
        return manual
    r = reason or ""
    if not in_guide:
        return ["bug", "疑似 bug：攻略数据缺这个任务，bot 不知道目标在哪，「目标太远」等过滤对它不生效"]
    if any(k in r for k in ("别的地图", "副本", "地铁", "map 369")):
        return ["limit", "bot 限制：不会专程去别的地图 / 副本做任务"]
    if any(k in r for k in ("精英", "没治疗", "围死", "打不了", "太高")):
        return ["ok", "不是 bug：队伍实力不够，战略放弃"]
    if any(k in r for k in ("被抢", "刷新点总被")):
        return ["ok", "不是 bug：刷新点被别的玩家抢"]
    if any(k in r for k in ("合队前不回去", "探索点在", "不回去做")):
        return ["ok", "不是 bug：路线安排，不回原区域"]
    if "进度没变" in r:
        return ["check", "待查：做了很久没进度，原因见说明"]
    return ["check", "待查"]


def _temp(lines):
    """run.log 里「不当目标」的任务：{标题: [次数, 最近时间, 最近原因]}"""
    out = {}
    for ln in lines:
        if "不当目标" not in ln:
            continue
        m = re.match(r"^\[(\d\d:\d\d):\d\d\]\[a\d\] (?:\[P\d+\] )?\[([^\]]+)\](.*?)不当目标", ln)
        if not m:
            continue
        why = re.sub(r"（\d+ 级(，队伍 \d+ 级)?）", "", m.group(3)).strip("，， ")
        why = re.sub(r"\d+ 码", "N 码", why)
        x = out.setdefault(m.group(2), [0, "", ""])
        x[0] += 1
        x[1], x[2] = m.group(1), why
    return out


def collect(data):
    files = [os.path.join(B, f) for f in ("quests.py", "quest_skips.json", "run.log", "roster.json")]
    files += [os.path.join(B, "roles", f) for f in sorted(os.listdir(os.path.join(B, "roles"))) if f.startswith("party_")]
    sig = tuple(int(os.path.getmtime(p)) if os.path.exists(p) else 0 for p in files)
    if _cache["out"] and (_cache["sig"] == sig or time.time() - _cache["t"] < 60):
        return _cache["out"]
    gids = _guide_ids()
    rows = []
    for qid, why in _comments_for(os.path.join(B, "quests.py")).items():
        rows.append({"id": qid, "src": "全局名单（quests.py）", "reason": why, "active": True, "ts": ""})
    try:
        auto = json.load(open(os.path.join(B, "quest_skips.json"), encoding="utf-8"))
    except (OSError, ValueError):
        auto = {}
    for k, v in auto.items():
        rows.append({"id": int(k), "src": "自动跳过（quest_skips.json）" if not v.get("reason", "").startswith("手动")
                     else "手动跳过（quest_skips.json）", "reason": v.get("reason", ""), "active": True,
                     "ts": v.get("ts", ""), "title": v.get("title"), "manual_bug": v.get("bug")})
    try:
        sys_path = os.path.join(B)
        import sys
        if sys_path not in sys.path:
            sys.path.insert(0, sys_path)
        import roster as _ro
        live = set(_ro.parties())
    except Exception:   # noqa: BLE001
        live = set()
    for f in sorted(os.listdir(os.path.join(B, "roles"))):
        m = re.match(r"party_(\w+)\.py$", f)
        if not m:
            continue
        if m.group(1) not in live:
            # 用户 2026-11-21：已经没有这个小队了，数据并入当前队伍一起看（原因照列，标明来自原小队、bot 现在不按它跳过）
            for qid, why in _comments_for(os.path.join(B, "roles", f)).items():
                rows.append({"id": qid, "src": f"原小队 {m.group(1)} 手册（已并入 {'、'.join(sorted(live)) or '?'}）",
                             "reason": why, "active": False, "ts": "", "merged": True})
            continue
        for qid, why in _comments_for(os.path.join(B, "roles", f)).items():
            rows.append({"id": qid, "src": f"小队 {m.group(1)} 手册（roles/{f}）", "reason": why,
                         "active": m.group(1) in live, "ts": ""})
    meta = _db_quests({r["id"] for r in rows})
    for r in rows:
        r["title"] = r.get("title") or (meta.get(r["id"]) or {}).get("title") or str(r["id"])
        r["level"] = (meta.get(r["id"]) or {}).get("level")
        r["in_guide"] = r["id"] in gids
        r["bug"] = _judge(r["reason"], r["in_guide"], r.pop("manual_bug", None))
        if not r["active"]:
            r["bug"] = ["check", "待确认：原小队已并入当前队伍，这条放弃现在不生效。原来放弃多是因为两人没治疗，"
                                 "合队后可能能做了；如果仍做不了，要搬到全局名单"]
    # 同一个任务来自多个来源时合成一行（用户 2026-11-21：数据要合并）
    by = {}
    rank = {"bug": 0, "check": 1, "limit": 2, "ok": 3}
    for r in rows:
        by.setdefault(r["id"], []).append(r)
    rows = []
    for qid, lst in by.items():
        pool = [r for r in lst if r["active"]] or lst
        b = min(pool, key=lambda r: rank.get(r["bug"][0], 9))["bug"]
        reasons = []
        for r in lst:
            if r["reason"] and r["reason"] not in reasons:
                reasons.append(r["reason"])
        rows.append(dict(lst[0], src="；".join(r["src"] for r in lst), reason=" ／ ".join(reasons),
                         active=any(r["active"] for r in lst), ts=max(r["ts"] for r in lst), bug=b))
    try:
        size = os.path.getsize(os.path.join(B, "run.log"))
        with open(os.path.join(B, "run.log"), "rb") as f:
            f.seek(max(0, size - 3_000_000))
            lines = f.read().decode("utf-8", "replace").splitlines()
    except OSError:
        lines = []
    temp = []
    main_titles = {r["title"]: r for r in rows}
    for title, (n, last, why) in sorted(_temp(lines).items(), key=lambda kv: -kv[1][0]):
        if title in main_titles:                       # 已在放弃名单里：并进那一行
            main_titles[title]["deferred"] = f"另外日志里「{why}，不当目标」{n} 次，最近 {last}"
            continue
        flag = (["check", "待查：查不到目标刷新点（探索类任务正常；杀怪 / 收集类说明攻略缺数据）"] if "位置不明" in why
                else ["ok", "按规则暂缓，路过再做"])
        temp.append({"title": title, "n": n, "last": last, "why": why, "bug": flag})
    out = {"rows": rows, "temp": temp[:40], "parties": sorted(live), "generated": time.strftime("%H:%M:%S")}
    _cache.update(sig=sig, out=out, t=time.time())
    return out
