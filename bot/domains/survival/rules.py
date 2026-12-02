"""survival 领域的规则表（docs/bot-domain-split.md 4.2「规则写成数据」）。

每条规则：编号、一句话说明、参数、是否生效、为什么关掉。water.py 的阈值从这里读（rule_param），不再在代码里写字面量。
新增 / 调整溺水和上岸相关的规则时先看这张表：同一件事已经有规则就改参数或合并，不要再加一条。
"""


class Rule:
    __slots__ = ("id", "desc", "params", "enabled", "why_off")

    def __init__(self, id, desc, params=None, enabled=True, why_off=""):
        self.id = id
        self.desc = desc
        self.params = dict(params or {})
        self.enabled = enabled
        self.why_off = why_off


# 用户 2026-12-02：服务器的 status.breath 和客户端呼吸条一致，只在头潜到水下时出现。没有 breath = 浮在水面满氧，
# 下面「按游泳时长判溺水」的几条都关掉（BREATH_TRUST）；要恢复旧判断，把 BREATH_TRUST 的 enabled 改成 False。
_TIMER_OFF = "BREATH_TRUST：没有呼吸条 = 浮在水面满氧，不按游泳时长判溺水（12-02 Wetlands 水塘困 40 分钟）"

RULES = [
    Rule("BREATH_TRUST", "相信服务器的呼吸条：没有 breath 就是头在水面上", {}),
    Rule("SURF_SHORE", "呼吸条消失后仍在水里，贴着水面直线游向最近的岸（不走沿水底的 goto）",
         {"window_s": 60, "lock_s": 20}),
    Rule("P394", "呼吸条 ≤ 这个百分比就接管上岸", {"breath_pct": 70}),
    Rule("P433", "头在水下先垂直上浮；连续这么多次呼吸没回升才去找岸", {"tries": 4}),
    Rule("P924", "上浮无效后锁定最近陆地，直到上岸 / 呼吸 <15% / 超时", {"none_s": 10, "lock_s": 40}),
    Rule("P929", "离岸预算：离最近陆地 d 码要 d/速度 + 余量秒，剩余呼吸不够就立刻返岸",
         {"swim_yps": 4.7, "breath_s": 60, "margin_s": 10}),
    Rule("P809", "水里被打且血量低于阈值先游向岸", {"hp": 80, "max_s": 25}),
    Rule("DIVE", "潜水开箱：单次最长秒数、剩余氧气下限、够得着的距离",
         {"max_s": 30, "reserve_s": 22, "reach": 4.0}),
    # 下面是按游泳时长判溺水的旧规则，BREATH_TRUST 生效时都不跑（代码保留，关掉 BREATH_TRUST 即恢复）
    Rule("P114", "没给呼吸值时潜到入水点 6 码以下 15 秒就上岸", {"dive_s": 15}, enabled=False, why_off=_TIMER_OFF),
    Rule("P317", "水面游泳超时（没给呼吸值）", {"surface_s": 75}, enabled=False, why_off=_TIMER_OFF),
    Rule("P840", "累计游泳计时：比入水点低 3 码且 ≥30 秒、或 ≥60 秒", {"low_s": 30, "total_s": 60},
         enabled=False, why_off=_TIMER_OFF),
    Rule("P501", "湖框里累计游泳 ≥20 秒", {"wet_s": 20}, enabled=False, why_off=_TIMER_OFF),
    Rule("P506", "goto 里游泳 >8 秒停步（lib.py）", {"swim_s": 8}, enabled=False, why_off=_TIMER_OFF),
    Rule("P753", "跟随赶路时有人游泳 ≥8 秒拆跟随、≥15 秒放弃这趟（brain.py）", {"unfollow_s": 8, "abort_s": 15},
         enabled=False, why_off=_TIMER_OFF),
]
_BY_ID = {r.id: r for r in RULES}


def rule(rid):
    return _BY_ID[rid]


def rule_param(rid, key):
    return _BY_ID[rid].params[key]


def enabled(rid):
    return _BY_ID[rid].enabled


def describe():
    return [{"id": r.id, "desc": r.desc, "params": r.params, "enabled": r.enabled, "why_off": r.why_off} for r in RULES]
