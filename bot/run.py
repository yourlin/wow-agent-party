"""Start both parties. Usage: python3 run.py [A|B|AB]"""
import sys
import time

import brain
import classes, items, quests, route, support
import danger, materials, professions, rolectl, tactics
import narrate
import hot as HOT
HOT.install(HOT.Hot([brain, route, support, quests, classes, items,
                     tactics, materials, professions, danger, rolectl, narrate],      # P40
                    log=lambda s: print(s, flush=True)))
brain._hot_watch_all()   # brain 导入时 hot 还没 install，领域模块 / orchestrator / watch 要在这里补登记
from actions import Member
import mcp as _mcp
from mcp import Agent
import roster as _roster

_mcp._narrate = narrate        # 旁白：动作前 /say 要做什么（2026-11-20）
# P107：编成以 bot/roster.json 为准（合队 / 拆队后重启也保持），没有这个文件就是 A 3 人 + B 2 人
ROSTER = {k: [(n, *_roster.CHARS[n]) for n in v] for k, v in _roster.parties().items()}

which = sys.argv[1] if len(sys.argv) > 1 else "AB"
parties = [brain.Party(k, [Member(Agent(n), name, cls) for n, name, cls in ROSTER[k]])
           for k in ROSTER if k in which]
brain.start(parties)
while True:
    time.sleep(60)
    for p in parties:
        if p.stop:
            continue                       # 已并入别的队（P107）
        print(f"== 小队{p.name}: " + ", ".join(
            f"{m.name} lv{m.level} hp{m.st.get('hp_pct')} kills{m.kills}" for m in p.members), flush=True)
