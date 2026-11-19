"""Start both parties. Usage: python3 run.py [A|B|AB]"""
import sys
import time

import brain
import classes, items, quests, route, support
import danger, materials, professions, rolectl, tactics
import hot as HOT
HOT.install(HOT.Hot([brain, route, support, quests, classes, items,
                     tactics, materials, professions, danger, rolectl],      # P40
                    log=lambda s: print(s, flush=True)))
from actions import Member
from mcp import Agent

ROSTER = {
    "A": [(1, "Linyeshone", "paladin"), (3, "Linyeshthree", "rogue"), (4, "Linyeshfour", "priest")],
    "B": [(2, "Linyeshtwo", "warrior"), (5, "Linyeshfive", "mage")],
}

which = sys.argv[1] if len(sys.argv) > 1 else "AB"
parties = [brain.Party(k, [Member(Agent(n), name, cls) for n, name, cls in ROSTER[k]])
           for k in which]
brain.start(parties)
while True:
    time.sleep(60)
    for p in parties:
        print(f"== 小队{p.name}: " + ", ".join(
            f"{m.name} lv{m.level} hp{m.st.get('hp_pct')} kills{m.kills}" for m in p.members), flush=True)
