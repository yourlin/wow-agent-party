"""开怪前的战力评估（用户 2026-11-21）：「打怪前要评估自己和怪的战力，怪群的话要把多个怪的战力叠加，
然后再决定要不要等人，还是现有的人马直接开打」。

单位：1.0 = 一个满血、和队伍同级的输出职业打一只同级普通怪。
- 怪的战力 = LVL_K ^ (怪等级 − 队伍等级) × 精英 3 / 稀有 3。LVL_K=1.45 来自 combat.jsonl：
  同级普通怪每场让一个人平均掉 7% 血，+2 级 15%，+3 级 42%，大约每高 1 级强 1.45 倍。
- 怪群 = 目标 + 目标 LINK_R 码内（会一起拉过来）的满血敌对怪 + 主动怪里警戒范围盖到开打位置的满血怪。
  被变羊 / 闷棍 / 分工控制中的怪不算。
- 队员战力 = 职业权重 × LVL_K ^ (自己等级 − 队伍等级) × 血量比例 × 资源系数（法系蓝少打折），
  复活虚弱 ×0.3，死亡 / 灵魂 0。队里有能用的治疗（在场、活着、蓝 ≥20%）整体 ×HEAL_MULT。
- 在场 = 离队长 PRESENT_R 码内；全员 = 所有活着的队员（不管离多远）。

决定：在场战力 ≥ 怪群 × MARGIN → 直接开打（有人掉队也不等）；
     在场不够、全员够 → 等人（不拉，等掉队的人到了再打）；
     全员都不够 → 不拉这群怪（换别的）。
"""
import time

from lib import dist

LVL_K = 1.45
LINK_R = 10          # 码：目标这么近内的怪会一起被拉
PRESENT_R = 40       # 码：离队长这么近算在场
MARGIN = 1.0
PACK_EXTRA = 0.15    # 怪群每多一只，总战力再加 15%（同时挨打、没时间回血，比逐只打更危险）
HEAL_MULT = 1.4
CLS_W = {"warrior": 1.0, "paladin": 1.0, "rogue": 1.0, "mage": 1.0, "warlock": 1.0, "hunter": 1.0,
         "druid": 0.9, "shaman": 0.9, "priest": 0.7}
CASTERS = {"mage", "priest", "warlock", "druid", "shaman", "paladin"}


def _lv(x):
    try:
        return x.level or 1
    except Exception:   # noqa: BLE001
        return 1


def party_level(party):
    lv = [_lv(x) for x in party.members if (x.st.get("life") or {}).get("state", "alive") == "alive"]
    return sum(lv) / len(lv) if lv else 1


def mob_power(e, plv):
    try:
        import brain as B
        rare = B._rare_mob(e.get("name") or "")
    except Exception:   # noqa: BLE001
        rare = False
    p = LVL_K ** ((e.get("level") or plv) - plv)
    if e.get("elite"):
        p *= 3
    elif rare:
        p *= 3
    return p


def member_power(x, plv):
    st = x.st or {}
    if (st.get("life") or {}).get("state", "alive") != "alive":
        return 0.0
    p = CLS_W.get(x.cls, 1.0) * LVL_K ** (_lv(x) - plv)
    p *= max(0.1, (st.get("hp_pct") or 100) / 100)
    pw = st.get("power") or {}
    if x.cls in CASTERS and pw.get("type") == "mana":
        p *= min(1.0, 0.4 + (pw.get("pct") or 100) / 100)
    try:
        import brain as B
        if B.res_sick_left(x) > 0:
            p *= 0.25      # P970 C：虚弱 −75% 属性（原 0.3），P665 / P723 战力对比按此算
    except Exception:   # noqa: BLE001
        pass
    return p


def _healer_ok(xs):
    for x in xs:
        if x.cls != "priest" or (x.st.get("life") or {}).get("state", "alive") != "alive":
            continue
        if ((x.st.get("power") or {}).get("pct") or 100) >= 20:
            return True
    return False


def pack(m, party, e, ents):
    """目标会带出来的怪群（含目标本身）。"""
    import tactics as T
    ep = e.get("pos")
    if not ep:
        return [e]
    now = time.time()
    cc = party.__dict__.get("cc", {}) if party is not None else {}
    mn = min((_lv(x) for x in party.members), default=1)
    out = [e]
    for o in ents:
        if o.get("id") == e.get("id") or not T.hostile_alive(o) or not o.get("pos"):
            continue
        if (o.get("hp") or {}).get("pct", 100) < 100 or T.sapped(o["id"]) or cc.get(o["id"], 0) > now:
            continue
        d = dist(o["pos"], ep)
        if d <= LINK_R or (o.get("aggressive") and d <= T.aggro_radius(o.get("level"), mn) + 3):
            out.append(o)
    return out


def assess(m, party, e, ents=None):
    """返回 {act: go|wait|skip, now, full, need, mobs, present, missing, txt}。"""
    if ents is None:
        ents = m.look(limit=60)
    plv = party_level(party)
    mobs = pack(m, party, e, ents)
    need = sum(mob_power(o, plv) for o in mobs) * (1 + PACK_EXTRA * (len(mobs) - 1)) * MARGIN
    lp = m.pos
    present, missing = [], []
    for x in party.members:
        if (x.st.get("life") or {}).get("state", "alive") != "alive":
            continue
        xp = x.st.get("pos")
        # P968：别的地图的队员坐标不可比，不算在场（只算 missing）
        if x is m or (xp and x.map == m.map and dist(lp, (xp["x"], xp["y"])) <= PRESENT_R):
            present.append(x)
        else:
            missing.append(x)
    now_p = sum(member_power(x, plv) for x in present) * (HEAL_MULT if _healer_ok(present) else 1.0)
    allx = present + missing
    full_p = sum(member_power(x, plv) for x in allx) * (HEAL_MULT if _healer_ok(allx) else 1.0)
    if now_p >= need:
        act = "go"
    elif full_p >= need and missing:
        act = "wait"
    else:
        act = "skip"
    wet_txt = ""
    try:                                   # P610：怪群里有站在 Lake Everstill 水里的怪：水中战斗不按陆地估战力，直接 skip（顺手打 / P557 协助 / 撤退判断共用）
        import tactics as _T
        _wet = [o for o in mobs if _T.mob_in_water(m.map, o.get("pos"))]
        if _wet:
            act = "skip"
            wet_txt = f"；{_wet[0].get('name')} 在 Lake Everstill 水里，不按陆地估战力 [P610]"
    except Exception:   # noqa: BLE001
        pass
    names = {}
    for o in mobs:
        k = f"{o.get('name')}({o.get('level')}{'精英' if o.get('elite') else ''})"
        names[k] = names.get(k, 0) + 1
    mtxt = "、".join(f"{k}×{v}" if v > 1 else k for k, v in names.items())
    txt = (f"怪群 {mtxt} 战力 {need:.1f}；在场 {len(present)} 人 {now_p:.1f}"
           + (f"，全员 {full_p:.1f}（没到：{'、'.join(x.name for x in missing)}）" if missing else "") + wet_txt)
    return {"act": act, "now": now_p, "full": full_p, "need": need, "mobs": mobs,
            "present": present, "missing": missing, "txt": txt}
