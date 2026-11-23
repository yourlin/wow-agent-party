"""记录 tab（用户 2026-11-20：检查还有哪些收集的数据没有以视图展示）。把几份只在文件里的记录摆出来，只读：

  bot/server_changelog.jsonl  服务器更新日志（bot 每 10 分钟拉 changelog；之前的由主 agent 从 benilla issue 整理）
  bot/turnin_issues.jsonl     交任务失败 / 不去交的记录（为什么没交、交付人在哪）
  bot/bank_memory.json        每个角色上次开银行时记下的仓库内容
  bot/lockpick_learned.json   盗贼试过的带锁箱子：哪些能开锁、哪些不用 / 不能
  bot/server_version.json     当前服务器 api 版本
"""
import collections
import json
import os
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
B = os.path.join(ROOT, "bot")
_cache = {"sig": None, "out": None}
FILES = ("server_changelog.jsonl", "turnin_issues.jsonl", "bank_memory.json", "lockpick_learned.json",
         "server_version.json", "item_class.json")


def _jl(name, tail=None):
    """One JSON object per line; a line that holds several (hand-edited files lost a newline) yields each of
    them instead of being dropped whole."""
    out = []
    dec = json.JSONDecoder()
    try:
        with open(os.path.join(B, name), encoding="utf-8") as f:
            for ln in f:
                ln, i = ln.strip(), 0
                while i < len(ln):
                    try:
                        obj, i = dec.raw_decode(ln, i)
                    except ValueError:
                        break
                    out.append(obj)
                    while i < len(ln) and ln[i] in " \t,":
                        i += 1
    except OSError:
        pass
    return out[-tail:] if tail else out


def _j(name, default):
    try:
        return json.load(open(os.path.join(B, name), encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _names(ids=()):
    """物品 id → 名字（data/classic.db 的 item_template，只读）。"""
    out = {}
    ids = [int(i) for i in ids if str(i).isdigit()]
    if not ids:
        return out
    try:
        import sqlite3
        db = sqlite3.connect(f"file:{os.path.join(ROOT, 'data', 'classic.db')}?mode=ro", uri=True)
        q = "SELECT entry, name FROM item_template WHERE entry IN (%s)" % ",".join("?" * len(ids))
        out = {str(e): n for e, n in db.execute(q, ids)}
        db.close()
    except Exception:   # noqa: BLE001
        pass
    return out


def collect(data):
    sig = []
    for f in FILES:
        try:
            sig.append(os.path.getmtime(os.path.join(B, f)))
        except OSError:
            sig.append(0)
    if _cache["out"] and _cache["sig"] == sig:
        return _cache["out"]
    ti = _jl("turnin_issues.jsonl")
    agg = collections.OrderedDict()
    for r in ti:
        k = (r.get("quest"), r.get("who"))
        a = agg.setdefault(k, {"quest": r.get("quest"), "title": r.get("title"), "who": r.get("who"), "n": 0,
                               "last": None, "notes": None, "ender": (r.get("ender") or {}).get("name")})
        a["n"] += 1
        a["last"] = r.get("time")
        a["notes"] = "；".join(r.get("notes") or [])[:160]
    issues = sorted(agg.values(), key=lambda a: a["last"] or "", reverse=True)[:40]
    bm = _j("bank_memory.json", {}) or {}
    names = _names({k for v in bm.values() for k in (v.get("items") or {})})
    bank = {}
    for who, v in bm.items():
        bank[who] = {"t": v.get("t"), "items": sorted([[names.get(k, f"#{k}"), c] for k, c in (v.get("items") or {}).items()],
                                                      key=lambda x: -x[1])}
    out = {"version": _j("server_version.json", {}),
           "changelog": list(reversed(_jl("server_changelog.jsonl", 40))),
           "issues": issues, "issues_total": len(ti),
           "bank": bank,
           "lockpick": sorted((_j("lockpick_learned.json", {}) or {}).items()),
           "generated": time.strftime("%Y-%m-%d %H:%M:%S")}
    _cache.update(sig=sig, out=out)
    return out
