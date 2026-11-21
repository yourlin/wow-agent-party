"""离线看炉石该绑哪里：读队长和队员的真实任务日志（只读接口），按 brain.best_inn 算任务中心和最近的旅店。
用法：python3 scripts/sim_hearth.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bot"))
import brain as B  # noqa: E402
import roster  # noqa: E402
from actions import Member  # noqa: E402
from mcp import Agent  # noqa: E402


class P:
    pass


def main():
    keys = next(iter(roster.parties().values()))
    mems = [Member(Agent(n), roster.name(n), roster.CHARS[n][1]) for n in keys]
    for x in mems:
        x.status()
    p = P()
    p.members, p.leader, p.name = mems, mems[0], "A"
    st = mems[0].st
    home = st.get("home") or {}
    p.home = [home.get("x"), home.get("y"), home.get("z")] if home else None
    p.home_name = next((nm for hub, nm, mp, pos in B._INNS if p.home and B.dist(pos, p.home) < 30), "?")
    m = mems[0]
    c, n = B.quest_center(m, p)
    seen = set()
    for x in mems:
        for q in B.Q.quest_log(x):
            if q["id"] in seen:
                continue
            seen.add(q["id"])
            g = B.Q.guide().get(q["id"]) or {}
            pt = None
            if q.get("status") == "complete":
                pt = B.quest_ender_pos(m.map, q["id"])
            else:
                for o in g.get("objectives") or []:
                    for nm in [o.get("target")] + [s.get("name") for s in (o.get("sources") or []) if s.get("kind") == "kill_loot"]:
                        for sp in (B.db_spawns(m.map, nm) if nm else []):
                            if pt is None or B.dist(m.pos, sp) < B.dist(m.pos, pt):
                                pt = sp
            print(f"  [{q['id']}] {q['title']} lv{q.get('level')} {q.get('status')} → {pt and [round(v) for v in pt[:2]]}"
                  f"{' (太低)' if B.too_low(p, q.get('level')) else ''}")
    print("任务中心", c, "点数", n, "现在炉石", p.home_name)
    b = B.best_inn(m, p)
    print("最近旅店", b and (b[0], round(b[2])), "炉石点离任务中心", p.home and c and round(B.dist(c, p.home[:2])))


if __name__ == "__main__":
    main()
