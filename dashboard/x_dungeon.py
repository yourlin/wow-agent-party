"""副本 tab（用户 2026-11-24「Atlas：规划副本」+「副本准备度页」）。只读：

  guide/data/dungeons.json   副本资料：等级段、首领顺序、副本任务（Atlas 1.12 + classic.db）
  dashboard/state.json       data：每人等级、平均装等、任务日志
  bot/quests_done.json       每人交过的任务
  bot/orders.json            正在打的副本步骤：killed（打过的首领）
  bot/deaths.jsonl           在副本地图（map）里的死亡，按最近的首领归类
每个副本给出：队伍等级 vs 推荐等级段、每人副本任务（已接 / 已完成 / 已交 / 缺前置）、平均装等、进度和死亡。
"""
import json
import math
import os
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def collect(data):
    dg = {k: v for k, v in _load(os.path.join(ROOT, "guide", "data", "dungeons.json"), {}).items() if not k.startswith("_")}
    if not dg:
        return {"error": "guide/data/dungeons.json 不存在"}
    agents = (data or {}).get("agents") or _load(os.path.join(ROOT, "dashboard", "state.json"), {}).get("agents") or {}
    done = _load(os.path.join(ROOT, "bot", "quests_done.json"), {})
    orders = (_load(os.path.join(ROOT, "bot", "orders.json"), {}) or {}).get("steps") or []
    deaths = []
    try:
        for ln in open(os.path.join(ROOT, "bot", "deaths.jsonl"), encoding="utf-8").readlines()[-2000:]:
            try:
                deaths.append(json.loads(ln))
            except ValueError:
                pass
    except OSError:
        pass
    out = []
    for did, d in dg.items():
        chars = []
        for a in agents.values() if isinstance(agents, dict) else []:
            st = a.get("status") or {}
            lv = st.get("level_num") or st.get("level") or 0
            try:
                lv = int(str(lv).split()[-1]) if not isinstance(lv, int) else lv
            except ValueError:
                lv = 0
            log = {q.get("id"): q.get("status") for q in a.get("quests") or []}
            mine = set(done.get(a.get("name"), []))
            qs = {}
            for q in d.get("quests") or []:
                if q["id"] in mine:
                    s = "done"
                elif q["id"] in log:
                    s = "complete" if log[q["id"]] == "complete" else "have"
                elif q.get("prev") and q["prev"] not in mine:
                    s = "prev"
                elif lv and lv < q["level"] - 5 + 1:
                    s = "low"
                else:
                    s = "todo"
                qs[str(q["id"])] = s
            chars.append({"name": a.get("name"), "cls": a.get("class"), "lvl": lv, "ilvl": a.get("avg_ilvl"), "q": qs})
        lo, hi = d["level_range"]
        lv = [c["lvl"] for c in chars if c["lvl"]]
        st = next((s for s in orders if s.get("do") == "dungeon" and s.get("id") == did), None)
        bosses = [b.get("name") or b.get("object") for b in d["bosses"]]
        killed = (st or {}).get("killed") or []
        dd = [x for x in deaths if x.get("map") == d["map"]]
        by_boss = {}
        for x in dd:
            p = x.get("pos")
            if not p:
                continue
            b = min(d["bosses"], key=lambda b: math.dist((b["x"], b["y"]), p[:2]))
            k = b.get("name") or b.get("object")
            by_boss[k] = by_boss.get(k, 0) + 1
        out.append({"id": did, "name": d["name"], "zh": d.get("zh"), "range": [lo, hi], "min": d.get("min_level"),
                    "players": d.get("players"), "zone": d["entrance"].get("zone"),
                    "party_lo": min(lv) if lv else None, "party_avg": round(sum(lv) / len(lv), 1) if lv else None,
                    "in_range": sum(1 for x in lv if lo <= x <= hi), "n": len(lv),
                    "quests": d.get("quests") or [], "chars": chars, "bosses": bosses,
                    "optional": [b.get("name") for b in d["bosses"] if b.get("optional")],
                    "killed": killed, "active": bool(st and not st.get("done")), "deaths": len(dd), "deaths_by": by_boss})
    return {"dungeons": out, "generated": time.strftime("%Y-%m-%d %H:%M:%S")}
