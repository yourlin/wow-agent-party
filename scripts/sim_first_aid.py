"""离线看急救冲 75 的计划：每人技能值、该做的绷带、冲到 75 要几块亚麻布、全队缺多少、会去刷哪些怪。只读接口。
用法：python3 scripts/sim_first_aid.py
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bot"))
import brain as B  # noqa: E402
import materials as MAT  # noqa: E402
import roster  # noqa: E402
from actions import Member  # noqa: E402
from mcp import Agent  # noqa: E402


class P:
    pass


def main():
    keys = next(iter(roster.parties().values()))
    mems = [Member(Agent(n), roster.name(n), roster.CHARS[n][1]) for n in keys]
    p = P()
    p.members, p.leader, p.name = mems, mems[0], "A"
    for x in mems:
        x.status()
        x._party = p
        v = MAT.fa_value(x, fresh=True)
        print(f"{x.name:13s} 急救 {v:3d}  绷带 {MAT.fa_recipe(x, v)}  冲到 {MAT.FA_GOAL} 约要亚麻布 "
              f"{MAT.fa_cloth_need(x, v) if v < MAT.FA_GOAL else 0}  手上 {MAT.count(x, ('Linen Cloth',))}")
    print("全队缺亚麻布", MAT.fa_cloth_deficit(p))
    print("刷布 needs", B._cloth_needs(mems[0], p))


if __name__ == "__main__":
    main()
