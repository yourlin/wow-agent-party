"""读条施法后、读条结束前，bot 自己又发了什么动作（会打断读条的嫌疑）。数据：bot/combat_decisions.jsonl 的 acts。

用法：python3 scripts/cast_interrupt_check.py [--hours 6]
"""
import collections
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "bot"))
# 1.12 低等级读条时间（秒），引导技能按引导时长
CT = {"Lesser Heal": 2.0, "Heal": 3.0, "Smite": 2.0, "Mind Blast": 1.5, "Holy Light": 2.5, "Flash of Light": 1.5,
      "Frostbolt": 2.0, "Fireball": 2.5, "Arcane Missiles": 3.0, "Polymorph": 1.5, "Shadow Bolt": 2.5,
      "Renew": 0, "Heroic Strike": 0}


def main():
    hours = float(sys.argv[sys.argv.index("--hours") + 1]) if "--hours" in sys.argv else 6
    since = time.time() - hours * 3600
    acts = collections.defaultdict(dict)
    with open(os.path.join(ROOT, "bot", "combat_decisions.jsonl"), errors="replace") as f:
        for ln in f:
            try:
                d = json.loads(ln)
            except ValueError:
                continue
            for a in d.get("acts") or []:
                if a.get("t", 0) >= since:
                    acts[d["name"]][(a["t"], a.get("tool"), a.get("spell"))] = a
    out = collections.Counter()
    casts = collections.Counter()
    for name, A in acts.items():
        seq = sorted(A.values(), key=lambda a: a["t"])
        for i, a in enumerate(seq):
            ct = CT.get(a.get("spell") or "", 0) if a.get("tool") == "cast" else 0
            if not ct:
                continue
            casts[(name, a["spell"])] += 1
            for b in seq[i + 1:]:
                if b["t"] - a["t"] >= ct:
                    break
                if b.get("tool") in ("move_to", "cast", "follow", "use_item"):
                    out[(name, a["spell"], b.get("tool"), b.get("why"))] += 1
                    break
    print("读条中被自己下一个动作打断（角色, 读条技能, 下一个动作, 原因）：")
    for k, v in out.most_common(30):
        print(f"{v:5d} / {casts[k[:2]]:4d}  {k}")


if __name__ == "__main__":
    main()
