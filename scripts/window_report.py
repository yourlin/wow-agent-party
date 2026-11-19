"""统计一个时间窗口内 bot 的关键行为，用来检查改动效果（回城清包、攒任务、买包、天赋、飞行、施法失败、经验）。

用法：python scripts/window_report.py "21:38:06" [结束时间，默认现在]
时间是 run.log 里的北京时间（HH:MM:SS，同一天）。只读，不改任何东西。
"""
import os
import re
import sqlite3
import sys
from collections import Counter
from datetime import datetime

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
LOG = os.path.join(ROOT, "bot", "run.log")
DB = os.path.join(ROOT, "metrics", "metrics.db")
NAMES = {1: "圣骑士", 2: "战士", 3: "潜行者", 4: "牧师", 5: "法师"}

start = sys.argv[1]
end = sys.argv[2] if len(sys.argv) > 2 else "99:99:99"

lines = []
with open(LOG, encoding="utf-8", errors="replace") as f:
    for ln in f:
        m = re.match(r"\[(\d\d:\d\d:\d\d)\]\[a(\d)\] (.*)", ln)
        if m and start <= m.group(1) <= end:
            lines.append((m.group(1), int(m.group(2)), m.group(3)))

PATTERNS = [
    ("专程回城清包", "回城清理"),
    ("背包快满但先不回城", "先不回城"),
    ("清包没腾出格子→退避 30 分钟", "30 分钟内不再专程回城"),
    ("卖东西（每人每次）", "卖出 "),
    ("攒任务一起交", "再一起回去交"),
    ("交任务（每人每个）", "交任务 ["),
    ("买背包", "买背包"),
    ("钱不够没买包", "想买 "),
    ("加天赋点", "[天赋]"),
    ("开飞行点", "开飞行点"),
    ("飞行", "飞到"),
    ("顺路打怪", "先打掉附近的怪"),
    ("开战前用药剂/卷轴", "开战前使用"),
    ("做饭", "烹饪了"),
    ("收邮件", "[邮件] 收取"),
    ("死亡", "died"),
]
print(f"窗口 {start} → {lines[-1][0] if lines else '无日志'}（北京时间），共 {len(lines)} 行日志\n")
for title, pat in PATTERNS:
    hits = [(t, n) for t, n, x in lines if pat in x]
    who = Counter(NAMES.get(n, n) for _, n in hits)
    print(f"{title:<22} {len(hits):>4}  {dict(who) if hits else ''}")

# 施法失败：同一秒同一条只算一次
seen, cf = set(), Counter()
for t, n, x in lines:
    m = re.search(r"cast failed: (.+?) \((?:code )?([^)]+)\)", x)
    if m and (t, n, m.group(0)) not in seen:
        seen.add((t, n, m.group(0)))
        cf[f"{NAMES.get(n, n)} {m.group(1)} | {m.group(2)}"] += 1
print("\n施法失败（去重后）:")
for k, v in cf.most_common(10):
    print(f"  {v:>4}  {k}")
if not cf:
    print("  无")

# 经验：metrics.db 的 char_samples（ts 也是北京时间）
day = datetime.now().strftime("%Y-%m-%d")
try:
    db = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    print("\n经验（窗口内 total_xp 增量 / 等级）:")
    for n in ("Linyeshone", "Linyeshthree", "Linyeshfour", "Linyeshtwo", "Linyeshfive"):
        r = db.execute("SELECT MIN(total_xp), MAX(total_xp), MIN(level), MAX(level) FROM char_samples "
                       "WHERE name=? AND ts BETWEEN ? AND ?", (n, f"{day} {start}", f"{day} {end}")).fetchone()
        if r and r[0] is not None:
            print(f"  {n:<13} +{r[1] - r[0]:>5} 经验  等级 {r[2]}→{r[3]}")
except sqlite3.Error as ex:
    print("metrics.db 读取失败:", ex)
