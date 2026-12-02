"""只读：按 agent 类型统计最近 24 小时子代理的次数、credits 和模型（读 ~/.kiro/crew/subagents/*/state.json）。"""
import collections
import glob
import json
import os
import re
import time

SUB = os.path.expanduser("~/.kiro/crew/subagents")
now = time.time()
agg = collections.defaultdict(lambda: [0, 0.0, collections.Counter()])
for d in glob.glob(os.path.join(SUB, "*")):
    p = os.path.join(d, "tombstone.json") if os.path.exists(os.path.join(d, "tombstone.json")) else os.path.join(d, "state.json")
    try:
        if now - os.path.getmtime(p) > 86400:
            continue
        s = json.load(open(p))
    except (OSError, ValueError):
        continue
    task = json.dumps(s, ensure_ascii=False)
    if "wow-agent-party" not in task:
        continue
    m = re.search(r"run_(Linyesh\w+|party_\w)\.md|implement\.md|supervisor\.md|sop|daily", task)
    kind = (m.group(1) if m and m.group(1) else (m.group(0) if m else "其他"))
    if kind.startswith("Linyesh"):
        kind = "角色"
    cr = 0.0
    for k in ("credits", "credits_used", "usage_credits"):
        v = s.get(k) or (s.get("usage") or {}).get(k)
        if isinstance(v, (int, float)):
            cr = v
            break
    a = agg[kind]
    a[0] += 1
    a[1] += cr
    a[2][s.get("resolved_model") or s.get("model") or "?"] += 1
tot = sum(v[1] for v in agg.values())
for k, (n, cr, models) in sorted(agg.items(), key=lambda x: -x[1][1]):
    print(f"{k:16s} 次数 {n:4d}  credits {cr:7.1f}（{100 * cr / tot if tot else 0:4.1f}%）  平均 {cr / n if n else 0:5.2f}  模型 {dict(models)}")
print("合计", round(tot, 1))
