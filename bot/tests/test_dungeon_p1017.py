"""P1017：出本接人只接活着、不虚弱、原地卡在外面的人；战斗中 / 进本 60 秒内不出本。
运行：cd bot && PY -m unittest tests.test_dungeon_p1017"""
import os
import sys
import time
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import dungeon  # noqa: E402
from domains.party import regroup as RG  # noqa: E402


class A:
    def __init__(self, n=1, reply=None):
        self.n = n
        self.calls = []
        self.reply = reply

    def call(self, op, **kw):
        self.calls.append((op, kw))
        if op == "status":
            return {"map": 36, "pos": {"x": -12, "y": -373, "z": 60}}
        if op == "enter_dungeon" and self.reply is not None:
            return self.reply
        return {}


def mem(name, mp=0, life="alive", n=1, combat=False, atts=None, reply=None):
    m = types.SimpleNamespace(name=name, pos=(-11200, 1600, 30), cls="rogue", level=22, a=A(n, reply),
                              _following=False, _res_sick_until=0)
    m.st = {"hp_pct": 100, "combat": combat, "life": {"state": life}, "map": mp,
            "pos": {"x": -11200, "y": 1600, "z": 30}, "attacker_details": atts or []}
    m.map = mp
    return m


class Party:
    def __init__(self, members):
        self.members = members
        self.leader = members[0]


class NeedyTest(unittest.TestCase):
    def setUp(self):
        dungeon._P1017_IN.clear()
        dungeon._P1017_OUT.clear()

    def test_dead_ghost_sick_not_needy(self):
        me = mem("me", 36)
        ghost = mem("ghost", 0, life="ghost")
        dead = mem("dead", 0, life="dead")
        sick = mem("sick", 0)
        sick._res_sick_until = time.time() + 500
        party = Party([me, ghost, dead, sick])
        with mock.patch.object(dungeon, "P1017_STUCK_S", 0):
            self.assertEqual(dungeon.p1017_stuck_outside(party, me), [])
            self.assertEqual(RG._p966_needy(party, me), [])

    def test_alive_stuck_is_needy_only_after_timeout(self):
        me = mem("me", 36)
        stuck = mem("stuck", 0)
        party = Party([me, stuck])
        self.assertEqual(dungeon.p1017_stuck_outside(party, me), [])      # 刚看到，还没卡够久
        t0, p0, seen = party._p1017_book["stuck"]
        party._p1017_book["stuck"] = (t0 - dungeon.P1017_STUCK_S - 1, p0, seen)
        self.assertEqual(dungeon.p1017_stuck_outside(party, me), [stuck])
        stuck.st["pos"] = {"x": -11000, "y": 1600, "z": 30}      # 挪动了 200 码：重新计时
        self.assertEqual(dungeon.p1017_stuck_outside(party, me), [])

    def test_member_inside_not_needy(self):
        me = mem("me", 36)
        other = mem("other", 36)
        self.assertEqual(dungeon.p1017_stuck_outside(Party([me, other]), me), [])


class ExitGuardTest(unittest.TestCase):
    def setUp(self):
        dungeon._P1017_IN.clear()

    def test_combat_blocks(self):
        m = mem("m", 36, combat=True)
        ok, why = dungeon._p1017_may_exit(m, m.st, [], time.time())
        self.assertFalse(ok)
        m2 = mem("m2", 36)
        ok, _ = dungeon._p1017_may_exit(m2, m2.st, [{"distance": 5}], time.time())
        self.assertFalse(ok)

    def test_recent_entry_blocks_then_releases(self):
        m = mem("m", 36, n=7)
        dungeon._p1017_note(7, entered=True)
        self.assertFalse(dungeon._p1017_may_exit(m, m.st, [], time.time())[0])
        self.assertTrue(dungeon._p1017_may_exit(m, m.st, [], time.time() + 61)[0])

    def test_in_combat_reply_holds(self):
        m = mem("m", 36, n=8, reply={"error": {"error": "can't leave the dungeon while in combat", "ok": False}})
        now = time.time()
        dungeon._p1017_exit_call(m, now)
        self.assertFalse(dungeon._p1017_may_exit(m, m.st, [], now + 5)[0])
        self.assertTrue(dungeon._p1017_may_exit(m, m.st, [], now + 25)[0])


class InsideHoldTest(unittest.TestCase):
    def setUp(self):
        dungeon._P1017_IN.clear()

    def _run(self, me, party):
        from tests._patch import patch_fn  # noqa: E402  函数搬进领域模块后要连领域模块一起替换
        import brain
        with mock.patch.object(dungeon.time, "sleep"), patch_fn("log_every"):
            return dungeon.inside_hold(me, party)

    def test_dead_member_outside_no_exit_call(self):
        me = mem("me", 36)
        me.pos = (-12, -373, 60)
        party = Party([me, mem("dead", 0, life="ghost")])
        self._run(me, party)
        self.assertNotIn("enter_dungeon", [c[0] for c in me.a.calls])
        self.assertNotIn("move_to", [c[0] for c in me.a.calls if c[1].get("y") == -393.4])

    def test_stuck_member_exit_but_not_right_after_entry(self):
        me = mem("me", 36, n=5)
        me.pos = (-14, -390, 60)
        stuck = mem("stuck", 0)
        party = Party([me, stuck])
        dungeon.p1017_stuck_outside(party, me)
        t0, p0, seen = party._p1017_book["stuck"]
        party._p1017_book["stuck"] = (t0 - dungeon.P1017_STUCK_S - 1, p0, seen)
        dungeon._p1017_note(5, entered=True)      # 刚进本：不出
        self._run(me, party)
        self.assertNotIn("enter_dungeon", [c[0] for c in me.a.calls])
        dungeon._P1017_IN[5] = time.time() - 61      # 进本 61 秒后：出
        me._p977_t0 = None
        self._run(me, party)
        self.assertIn("enter_dungeon", [c[0] for c in me.a.calls])


if __name__ == "__main__":
    unittest.main()
