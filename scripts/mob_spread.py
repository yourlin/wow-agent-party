"""只读：按 150 码格子统计某几种怪在 classic.db 的刷新点分布，并给出离队长的距离。
用法：mob_spread.py "Mosshide Mongrel" "Mosshide Gnoll" ..."""
import collections
import math
import os
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "bot"))
import mcp  # noqa: E402

db = sqlite3.connect(os.path.join(HERE, "..", "data", "classic.db"))
p = mcp.Agent(1).call("status").get("pos") or {}
lp = (p.get("x", 0), p.get("y", 0))
print("队长", [round(v) for v in lp])
for nm in sys.argv[1:]:
    rows = db.execute("select c.position_x, c.position_y, t.MinLevel, t.MaxLevel, t.Rank from creature c "
                      "join creature_template t on t.entry=c.id where t.name=? and c.map=0", (nm,)).fetchall()
    if not rows:
        print(nm, "数据库里没有")
        continue
    cl = collections.Counter((round(r[0] / 150) * 150, round(r[1] / 150) * 150) for r in rows)
    print(f"{nm} {rows[0][2]}-{rows[0][3]} 级 rank {rows[0][4]}，共 {len(rows)} 个刷新点")
    for (x, y), n in cl.most_common(8):
        print(f"   ({x},{y}) {n} 个，离队长 {round(math.dist(lp, (x, y)))} 码")
