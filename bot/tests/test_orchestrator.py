"""行为优先级表（bot/orchestrator.py）和 brain 里的两张表。
运行：cd bot && PY -m unittest discover -s tests -t ."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import orchestrator as O  # noqa: E402


class FakeA:
    n = 1


class FakeM:
    a = FakeA()


def rec(calls, name, ret):
    def f(m, party):
        calls.append(name)
        return ret
    return f


class RunTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.old = O.CFG
        O.CFG = os.path.join(self.tmp, "behaviors.json")
        O._CFG.update({"t": 0.0, "mt": None, "disabled": set()})

    def tearDown(self):
        O.CFG = self.old
        O._CFG.update({"t": 0.0, "mt": None, "disabled": set()})

    def test_first_taker_wins(self):
        calls = []
        t = [O.B("a", rec(calls, "a", False)), O.B("b", rec(calls, "b", True)),
             O.B("c", rec(calls, "c", True)), O.B("main", rec(calls, "main", None), final=True)]
        self.assertEqual(O.run(t, FakeM(), None), "b")
        self.assertEqual(calls, ["a", "b"])

    def test_falls_through_to_final(self):
        calls = []
        t = [O.B("a", rec(calls, "a", False)), O.B("main", rec(calls, "main", None), final=True)]
        self.assertEqual(O.run(t, FakeM(), None), "main")
        self.assertEqual(calls, ["a", "main"])

    def test_disabled_behavior_is_skipped_but_final_never(self):
        with open(O.CFG, "w") as f:
            json.dump({"disabled": ["a", "main"]}, f)
        calls = []
        t = [O.B("a", rec(calls, "a", True)), O.B("main", rec(calls, "main", None), final=True)]
        self.assertEqual(O.run(t, FakeM(), None), "main")
        self.assertEqual(calls, ["main"])

    def test_broken_config_disables_nothing(self):
        with open(O.CFG, "w") as f:
            f.write("{not json")
        calls = []
        t = [O.B("a", rec(calls, "a", True)), O.B("main", rec(calls, "main", None), final=True)]
        self.assertEqual(O.run(t, FakeM(), None), "a")

    def test_exception_propagates(self):
        def boom(m, party):
            raise KeyError("pos")
        t = [O.B("a", boom), O.B("main", rec([], "main", None), final=True)]
        with self.assertRaises(KeyError):
            O.run(t, FakeM(), None)

    def test_fast_tick_return_line_is_sampled(self):
        """快速返回的 tick 会被抽样跟踪，记下行为函数从哪一行 return。"""
        O._SPOTS.clear(); O._FAST.clear(); O._TL.trace_t = 0
        def spin(m, party):
            return True
        t = [O.B("spin", spin), O.B("main", rec([], "main", None), final=True)]
        O.run(t, FakeM(), None)            # 第一次：发现快速返回，安排下一次跟踪
        O.run(t, FakeM(), None)            # 第二次：跟踪
        self.assertEqual(O._FAST.get(("leader", "spin")), 2)
        spots = [k for k in O._SPOTS if k[1] == "spin"]
        self.assertEqual(len(spots), 1)
        self.assertTrue(spots[0][2].startswith("test_orchestrator.py:"))


class BrainTablesTest(unittest.TestCase):
    """两张表的顺序和原来包装链一致：最后包上去的一层最先运行，main（原 leader_tick 主体）最后。"""

    @classmethod
    def setUpClass(cls):
        import ast
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = open(os.path.join(here, "brain.py")).read()
        cls.tree = ast.parse(src)

    def _table(self, name):
        for n in self.tree.body:
            if isinstance(n, ast_Assign()) and getattr(n.targets[0], "id", "") == name:
                return [e.args[0].value for e in n.value.elts]
        self.fail(name)

    def test_leader_order(self):
        self.assertEqual(self._table("LEADER_BEHAVIORS"),
                         ["p966", "p948", "p944", "p925", "p928", "p921", "p905", "p649", "p638",
                          "stk", "opp", "sw",
                          # leader_tick 主体拆成的段，顺序和原函数里一致（_LT_SEGMENTS）
                          "lt_prelude", "lt_common", "lt_anchor_rest", "lt_assist", "lt_ghosts", "lt_repair",
                          "lt_meet", "lt_sick", "lt_far", "lt_bags", "lt_leader_fix", "lt_cleanup", "lt_train",
                          "lt_work"])

    def test_follower_order(self):
        self.assertEqual(self._table("FOLLOWER_BEHAVIORS"), ["p1002", "p948", "sick",
                          "ft_hold", "ft_common", "ft_dungeon", "ft_dive", "ft_puller", "ft_pull_wait", "ft_rest"])

    def test_leader_segments_match_table(self):
        """行为表里 lt_* 的顺序和 _LT_SEGMENTS 一致，最后一个 lt_work 是 final。"""
        import brain
        segs = [b for b in brain.LEADER_BEHAVIORS if b.name.startswith("lt_")]
        self.assertEqual([b.name for b in segs], ["lt_" + f.__name__[len("_lt_"):] for f in brain._LT_SEGMENTS])
        self.assertTrue(segs[-1].final)
        self.assertEqual(sum(1 for b in brain.LEADER_BEHAVIORS if b.final), 1)

    def test_follower_segments_match_table(self):
        import brain
        segs = [b for b in brain.FOLLOWER_BEHAVIORS if b.name.startswith("ft_")]
        self.assertEqual([b.name for b in segs], ["ft_" + f.__name__[len("_ft_"):] for f in brain._FT_SEGMENTS])
        self.assertTrue(segs[-1].final)
        self.assertEqual(sum(1 for b in brain.FOLLOWER_BEHAVIORS if b.final), 1)

    def test_no_wrapper_chain_left(self):
        import ast
        defs = [n.name for n in self.tree.body if isinstance(n, ast.FunctionDef)]
        self.assertEqual(defs.count("leader_tick"), 1)
        self.assertEqual(defs.count("follower_tick"), 1)


def ast_Assign():
    import ast
    return ast.Assign


if __name__ == "__main__":
    unittest.main()
