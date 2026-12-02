"""P1001：杂事（训练师 / 商人 / 交任务）路线经过比自己高 ≥4 级的怪刷新点时，lethal_on_route 要拒绝。
12-02 12:10 全队从 (-3750,-958) 去 Azar Stronghammer (-5586,-542)，路线经过 (-4101,-841) 的 28–29 级 Bluegill Raider，
4 人（24–26 级）被杀；原 LETHAL_GAP=8 不拦。"""
import math
import os
import sys
import unittest

_BOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, _BOT)
import danger  # noqa: E402

try:
    sys.path.insert(0, os.path.join(os.path.dirname(_BOT), "namigator"))
    import navigate as _nav  # noqa: E402
except Exception:   # noqa: BLE001
    _nav = None

KW = dict(gap=danger.P1001_GAP, extra=danger.P1001_EXTRA, home_r=danger.P1001_HOME_R)
CAMP = (-4101, -841)


class P1001Test(unittest.TestCase):
    def test_gap_semantics(self):
        # 直线路线穿过 Bluegill Raider 刷新点 (-4121,-846)（28–29 级）
        path = [(-4000.0, -900.0, 0.0), (-4121.0, -846.0, 0.0), (-4300.0, -800.0, 0.0), (-4500.0, -700.0, 0.0)]
        here = (-3750.0, -958.0, 0.0)
        self.assertIsNone(danger.lethal_on_route(0, path, here, 25))             # 原 gap=8：不拦
        r = danger.lethal_on_route(0, path, here, 25, **KW)                      # 杂事：拦
        self.assertIsNotNone(r)
        self.assertGreaterEqual(r[1], 29)
        self.assertIsNone(danger.lethal_on_route(0, path, here, 27, **KW))       # 只差 2 级不拦
        # 人已站在高级怪 60 码内（脱身）：不拦
        self.assertIsNone(danger.lethal_on_route(0, path, (-4110.0, -850.0, 0.0), 25, **KW))

    def test_real_route_to_ironforge_side(self):
        """本地网格：Menethil 湖边 → (-5400,-560)（Thunderbrew 一侧）。直接最短路擦过 29 级刷新点被拒，safer_path 绕开 >45 码。"""
        if _nav is None:
            self.skipTest("navigate 不可用")
        end = (-5400.0, -560.0, 397.7)
        for sx, sy in ((-3760.0, -935.0), (-3700.0, -950.0), (-3800.0, -900.0)):
            z = _nav.find_height(0, sx, sy, near_z=5)
            if z is None:
                continue
            start = (sx, sy, z)
            base = _nav.find_path(0, start, end)
            if not base:
                self.skipTest("本地网格无路线")
            near_base = min(math.dist(p[:2], CAMP) for p in base)
            r = danger.lethal_on_route(0, base, start, 25, **KW)
            self.assertTrue(r is not None or near_base > 40, f"{start} 直接最短路离 {CAMP} {near_base:.0f} 码却没被拒")
            safer, _d, _note = danger.safer_path(_nav, 0, start, end, 25)
            near = min(math.dist(p[:2], CAMP) for p in safer)
            self.assertTrue(near > 45 or danger.lethal_on_route(0, safer, start, 25, **KW) is not None,
                            f"{start} 路线离 {CAMP} {near:.0f} 码且未被拒")


if __name__ == "__main__":
    unittest.main()
