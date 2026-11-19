"""导出游戏名称的中文对照表 dashboard/zh_names.json（英文名 → 中文名）：任务、物品、怪物 / NPC、物体。

数据来自 cmangos 世界库的 locales_* 表（loc4 = zhCN）。本机的世界库在门户开发数据库（wow-portal-db）里，
用门户代码的连接读取，凭证从门户的 env 文件传入，不经过这个脚本：

  systemd-run --user --wait --pipe -q \
    -p EnvironmentFile=/home/ec2-user/wow-portal-dev/secrets/portal.env \
    -p WorkingDirectory=/home/ec2-user/wowwebapps \
    /home/ec2-user/wowwebapps/.venv/bin/python scripts/export_zh_names.py /home/ec2-user/wow-agent-party

同一个英文名对应多个中文名时取出现次数最多的那个。只读数据库。
"""
import collections
import json
import os
import sys

sys.path.insert(0, "/home/ec2-user/wowwebapps")
from core import db  # noqa: E402

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W = db.WORLD
SRC = [
    ("quest", f"SELECT q.Title AS en, l.Title_loc4 AS zh FROM `{W}`.`quest_template` q "
              f"JOIN `{W}`.`locales_quest` l ON l.entry = q.entry"),
    ("item", f"SELECT i.name AS en, l.name_loc4 AS zh FROM `{W}`.`item_template` i "
             f"JOIN `{W}`.`locales_item` l ON l.entry = i.entry"),
    ("creature", f"SELECT c.Name AS en, l.name_loc4 AS zh FROM `{W}`.`creature_template` c "
                 f"JOIN `{W}`.`locales_creature` l ON l.entry = c.Entry"),
    ("object", f"SELECT g.name AS en, l.name_loc4 AS zh FROM `{W}`.`gameobject_template` g "
               f"JOIN `{W}`.`locales_gameobject` l ON l.entry = g.entry"),
]

votes = collections.defaultdict(collections.Counter)
for kind, sql in SRC:
    n = 0
    for r in db.query(W, sql):
        en, zh = (r.get("en") or "").strip(), (r.get("zh") or "").strip()
        if en and zh and zh != en and zh.upper() != "NULL":
            votes[en][zh] += 1
            n += 1
    print(f"{kind}: {n} 条有中文")
out = {en: c.most_common(1)[0][0] for en, c in sorted(votes.items())}
path = os.path.join(ROOT, "dashboard", "zh_names.json")
with open(path + ".tmp", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
os.replace(path + ".tmp", path)
print(f"写入 {path}：{len(out)} 个英文名")
