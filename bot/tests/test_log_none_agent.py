"""2026-12-02「npc action error: 'NoneType' object has no attribute 'n'」：
_p786_note_dests 用 log_every(None, ...) 记日志，lib.log 取 a.n 抛异常，异常抛出 maybe_fly 的起飞回调，那个人没起飞。"""
import io
import os
import sys
import time
import unittest
from contextlib import redirect_stdout

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import lib  # noqa: E402


class LibLogTest(unittest.TestCase):
    def test_log_accepts_none(self):
        buf = io.StringIO()
        with redirect_stdout(buf):
            lib.log(None, "hello")
        self.assertIn("[a-] hello", buf.getvalue())


class NoteDestsTest(unittest.TestCase):
    def test_note_dests_saves_without_raising(self):
        import brain  # noqa: F401
        from domains.movement import travel

        class A:
            n = 7

        class Leader:
            a = A()

        class P:
            leader = Leader()

            def __init__(self):
                self.saved = 0

            def save(self):
                self.saved += 1

        party = P()
        r = {"here": {"id": 1}, "destinations": [{"id": 2, "name": "x"}, {"id": 3, "name": "y"}]}
        orig = travel._fp_nodes
        travel._fp_nodes = lambda _r: (1, [{"id": 2}, {"id": 3}])
        try:
            buf = io.StringIO()
            with redirect_stdout(buf):
                travel._p786_note_dests(party, f"npc-{time.time()}", r)   # 新 NPC：会落盘并记日志
        finally:
            travel._fp_nodes = orig
        self.assertEqual(party.saved, 1)
        self.assertIn("[a7] [P958] 记下并落盘", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
