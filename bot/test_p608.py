# P608：_p602_pick 返回值必须是 3 元组；goto 包装遇到 2 元组目标要补 z，不能抛 TypeError。
# 运行：python3.12 bot/test_p608.py
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))
import brain  # noqa: E402


def test_pick_returns_xyz():
    sp = [(10.0, 10.0, 10, 0, "Boar"), (500.0, 500.0, 10, 0, "Boar")]
    hi = [(11.0, 11.0, 30, 0, "Wolf")] * 2   # p 附近有 2 个高级点，会触发改点
    orig_sp, orig_hi = brain._p602_spawns, brain._p602_hi
    try:
        brain._p602_spawns = lambda mp: sp + hi
        brain._p602_hi = lambda mp, p, lvl: 2 if abs(p[0] - 10) < 20 else 0
        for p in ((10.0, 10.0), (10.0, 10.0, 7.5)):
            r = brain._p602_pick(0, "Boar", p, 10)
            assert r is not None and len(r) == 3, r
            assert r[:2] == (500.0, 500.0)
    finally:
        brain._p602_spawns, brain._p602_hi = orig_sp, orig_hi


def test_goto_fills_missing_z():
    seen = []
    orig_lib_goto, orig_pos = brain._lib_goto, brain._lib.pos
    brain._lib_goto = lambda a, *args, **kw: seen.append(args) or True
    brain._lib.pos = lambda a: (0.0, 0.0, 42.0)

    class A:
        n = "x"
    try:
        brain.goto(A(), 1.0, 2.0)
        brain.goto(A(), 1.0, 2.0, 3.0)
    finally:
        brain._lib_goto, brain._lib.pos = orig_lib_goto, orig_pos
    assert seen[0] == (1.0, 2.0, 42.0) and seen[1] == (1.0, 2.0, 3.0), seen


if __name__ == "__main__":
    test_pick_returns_xyz()
    test_goto_fills_missing_z()
    print("ok")
