"""Group combat tactics (hot-reloaded through brain).

- pick_target: prefer ISOLATED quest/grind mobs (fewest other hostiles around it)
- pull: a ranged member pulls from max range; melee waits until the mob has come to us
- positioning: rogue goes behind the target, casters keep 18–28 yd and away from other mobs
- multi-mob: crowd-control the toughest add (Polymorph / Gouge / Frost Nova), kill one at a time
- interrupts: caster-type mobs get Kick / Pummel / Shield Bash / Counterspell / Earth Shock

Limits of the API: look() has no mob cast bars, target-of-target or mob auras, so interrupts are
used on caster-type mobs whenever ready, and CC expiry is tracked by timers.
"""
import math
import time

import classes as C
import decisions as DEC
import stats
from lib import dist, log

from domains._infra import log_every_t  # noqa: E402,F401
from domains.world import zones as _ZN  # noqa: E402
from domains.survival import water as _SW  # noqa: E402
import importlib as _ilD
_ilD.reload(DEC)      # decisions 不在热更新列表里：tactics 每次热更新时一起刷新

RANGED = {"mage", "priest", "warlock", "hunter"}
MELEE = {"warrior", "rogue", "paladin"}
AGGRO_R = 20            # base aggro radius at equal level (yd); ±1 per level difference
SOCIAL_R = 10           # assist radius: server default 5 yd, some mobs more — 10 is the safe estimate
PULL_RANGE = 27
CASTER_WORDS = ("Mage", "Seer", "Shaman", "Geomancer", "Mystic", "Priest", "Shadowcaster",
                "Warlock", "Conjurer", "Necromancer", "Acolyte", "Oracle", "Witch", "Sorcer",
                "Cultist", "Magus", "Channeler", "Caster", "Druid", "Healer")
PULL_SPELLS = {"mage": ["Frostbolt", "Fireball"], "priest": ["Shadow Word: Pain", "Smite"],
               "warlock": ["Shadow Bolt"], "hunter": ["Auto Shot"]}
INTERRUPTS = {"rogue": ["Kick"], "warrior": ["Pummel", "Shield Bash"], "mage": ["Counterspell"],
              "shaman": ["Earth Shock"]}
CC_SPELLS = {"mage": [("Polymorph", 20)], "rogue": [("Gouge", 4)],
             "paladin": [("Hammer of Justice", 5)], "priest": [("Shackle Undead", 30)]}

# ---- crowd-control immunity (from the server DB: creature type + MechanicImmuneMask) ----
import json as _json
import os as _os
_CI = {}
try:
    for _r in _json.load(open(_os.path.join(_os.path.dirname(__file__), "creature_info.json"))):
        _CI.setdefault(_r["name"], _r)
except (OSError, ValueError):
    pass
# creature types: 1 beast 2 dragonkin 3 demon 4 elemental 5 giant 6 undead 7 humanoid 8 critter 9 mechanical
# mechanic ids (mask bit = 1 << (id-1)): 7 root, 12 stun, 13 freeze, 14 knockout/incapacitate,
#   17 polymorph, 20 shackle, 30 sapped
CC_RULES = {
    "Polymorph":         {"types": {1, 7, 8}, "mech": [17]},
    "Shackle Undead":    {"types": {6},       "mech": [20]},
    "Sap":               {"types": {7},       "mech": [14, 30]},
    "Gouge":             {"types": None,      "mech": [14]},
    "Hammer of Justice": {"types": None,      "mech": [12]},
    "Kidney Shot":       {"types": None,      "mech": [12]},
    "Cheap Shot":        {"types": None,      "mech": [12]},
    "Frost Nova":        {"types": None,      "mech": [13, 7]},
}
BOSS_RANK = 3


def cc_allowed(mob_name, spell):
    """False if this mob type/immunity makes the spell useless (or we've seen it resist)."""
    learned = _IMMUNE_SEEN.get(mob_name, set())
    if spell in learned:
        return False
    info = _CI.get(mob_name)
    rule = CC_RULES.get(spell)
    if not info or not rule:
        return True                       # unknown mob: allowed (runtime learning covers it)
    if (info.get("rank") or 0) >= BOSS_RANK:
        return False
    if rule["types"] is not None and info.get("type") not in rule["types"]:
        return False
    mask = info.get("immune") or 0
    return not any(mask & (1 << (mech - 1)) for mech in rule["mech"])


_IMMUNE_SEEN = {}                         # mob name → spells the server said it's immune to


def note_immune(mob_name, spell, result):
    if "immune" in str(result).lower():
        _IMMUNE_SEEN.setdefault(mob_name, set()).add(spell)
        log_fn = globals().get("log")
        if log_fn:
            log_fn(None, f"{mob_name} 免疫 {spell}，以后不再尝试") if False else None


def aggro_radius(mob_level, my_level):
    """cmangos: clamp(20 - (player_level - mob_level), 5, 45); diff counted up to 25 levels.
    Pass the LOWEST party level as my_level."""
    diff = max(-25, min(25, my_level - (mob_level or my_level)))
    return max(5, min(45, AGGRO_R - diff))


def is_caster(e):
    return any(w in e.get("name", "") for w in CASTER_WORDS)


def hostile_alive(e):
    return e.get("kind") == "creature" and e.get("alive", True) and e.get("reaction") == "hostile"


def isolation(e, ents):
    """How many other live hostiles would likely join if we pull e."""
    n = 0
    for o in ents:
        if o is e or not hostile_alive(o):
            continue
        if dist(o["pos"], e["pos"]) <= SOCIAL_R:
            n += 1
    return n


# P23：够不到/打不动的怪（target id → 到期时间）。热更新时保留旧表。
BAD_TARGETS = globals().get("BAD_TARGETS", {})
TARGET_FAILS = globals().get("TARGET_FAILS", {})     # target id → 连续没打下来的场数
GHOST_FAILS = globals().get("GHOST_FAILS", {})       # P66：attacker_details 里有、视野里看不到的攻击者 → 次数
BAD_TARGET_S = 900
Z_PREFER = 6                                          # 高度差小于这个的怪优先（避开矿洞上下层）


def is_bad(eid):
    t = BAD_TARGETS.get(eid)
    if t is None:
        return False
    if t < time.time():
        BAD_TARGETS.pop(eid, None)
        TARGET_FAILS.pop(eid, None)
        return False
    return True


def mark_bad(eid, why=""):
    BAD_TARGETS[eid] = time.time() + BAD_TARGET_S
    TARGET_FAILS.pop(eid, None)


def note_result(eid, killed, engaged):
    """同一只怪连续 2 场没打死且没交上手 → 15 分钟不选它。返回 True 表示刚被标记。"""
    if killed or engaged:
        TARGET_FAILS.pop(eid, None)
        return False
    TARGET_FAILS[eid] = TARGET_FAILS.get(eid, 0) + 1
    if TARGET_FAILS[eid] >= 2:
        mark_bad(eid)
        return True
    return False


def pick_target(cands, ents, me=None):
    """Not marked unreachable; similar height first (P23); then isolated, then nearest."""
    cands = [e for e in cands or [] if not is_bad(e.get("id")) and not sapped(e.get("id"))   # 闷棍中的不打
             and AVOID.get(e.get("id"), 0) < time.time()]                  # P98：没有治疗时暂不拉的怪
    if not cands:
        return None

    def zpen(e):
        if not me or len(me) < 3 or me[2] is None or not e.get("pos") or e["pos"][2] is None:
            return 0
        return 0 if abs(e["pos"][2] - me[2]) < Z_PREFER else 1
    best = min(cands, key=lambda e: (zpen(e), isolation(e, ents), e["distance"]))
    if len(cands) > 1:
        DEC.note_pick(cands, ents, best)      # Decider D6：拉怪时比较过的候选（孤立度、距离）
    return best


# ---------------- positioning helpers ----------------
def behind_point(e, d=2.5):
    f = e.get("facing") or 0.0
    x, y, z = e["pos"]
    return x - math.cos(f) * d, y - math.sin(f) * d, z


def _behind_of(m, e):
    """m 站在 e 的背后半圈（和 classes.is_behind 同一判法，但对任意怪）。拿不到朝向按不在背后算。"""
    f, tp = e.get("facing"), e.get("pos")
    if f is None or not tp:
        return False
    try:
        me = m.pos
    except Exception:   # noqa: BLE001
        return False
    dx, dy = me[0] - tp[0], me[1] - tp[1]
    d = math.hypot(dx, dy)
    return d >= 0.3 and (math.cos(f) * dx + math.sin(f) * dy) / d < -0.17


# 用户 2026-12-01「战士拉怪，要把怪的朝向，拉到让怪背对远程的队友」：坦克站到「远程 / 治疗重心」的对面，
# 怪面朝坦克，背对远程（盗贼也就在远程这一侧打背后）。偏离超过 TANK_FACE_DEG 才挪，每 TANK_FACE_GAP 秒最多挪一次
TANK_FACE_DEG = 50
TANK_FACE_GAP = 4.0
TANK_FACE_D = 2.5
RANGED_CLS = {"mage", "priest", "warlock", "hunter"}


def tank_face_spot(m, party, e):
    """坦克该站的点（怪的另一侧、背对远程）；不需要挪时返回 None。"""
    if party is None or not e.get("pos"):
        return None
    tp = e["pos"]
    rs = [x for x in party.members if x is not m and x.cls in RANGED_CLS
          and (x.st.get("life") or {}).get("state", "alive") == "alive"]
    pts = []
    for x in rs:
        try:
            p = x.pos
        except Exception:   # noqa: BLE001
            continue
        if p and math.dist(p[:2], tp[:2]) <= 45:
            pts.append(p)
    if not pts:
        return None
    cx, cy = sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
    vx, vy = tp[0] - cx, tp[1] - cy                   # 远程 → 怪 的方向，坦克站在怪的这一侧更远处
    n = math.hypot(vx, vy)
    if n < 1:
        return None
    ux, uy = vx / n, vy / n
    me = m.pos
    mx, my = me[0] - tp[0], me[1] - tp[1]
    mn = math.hypot(mx, my)
    if mn >= 0.3 and (mx * ux + my * uy) / mn >= math.cos(math.radians(TANK_FACE_DEG)):
        return None                                   # 已经在对面（怪背对远程）
    return tp[0] + ux * TANK_FACE_D, tp[1] + uy * TANK_FACE_D, tp[2]


def safe_caster_spot(m, target, ents, lo=18, hi=27):
    """A point lo..hi yd from the target, on our side, away from other hostiles."""
    me = m.pos
    tx, ty, tz = target["pos"]
    dx, dy = me[0] - tx, me[1] - ty
    d = math.hypot(dx, dy) or 1.0
    best, best_s = None, -1e9
    for ang in (0, 0.5, -0.5, 1.0, -1.0):
        ca, sa = math.cos(ang), math.sin(ang)
        ux, uy = (dx * ca - dy * sa) / d, (dx * sa + dy * ca) / d
        r = (lo + hi) / 2
        p = (tx + ux * r, ty + uy * r, tz)
        others = [o for o in ents if hostile_alive(o) and o["id"] != target["id"]]
        low = min(x.level for x in getattr(m, "_party").members) if getattr(m, "_party", None) else m.level
        clear = min((dist(p, o["pos"]) - aggro_radius(o.get("level"), low) for o in others), default=99)
        s = clear - abs(ang) * 3
        if s > best_s:
            best, best_s = p, s
    return best


# ---------------- skills ----------------
def try_cast(m, names, target=None):
    for n in names:
        if m.spell(n):
            cd = m.__dict__.setdefault("_cd", {})
            if cd.get(n, 0) > time.time():
                continue
            if m.cast(n, target):
                sp = m.spell(n)
                cdms = (sp or {}).get("cooldown_ms") or 0
                if cdms:
                    cd[n] = time.time() + cdms / 1000
                return n
    return None


def _has_shield(m):
    """副手槽里是不是盾牌（缓存 15 秒，避免每次打断都调 equipment）。读不到就当有，不挡技能。"""
    c = m.__dict__.get("_shield_cache")
    now = time.time()
    if c and now - c[0] < 15:
        return c[1]
    ok = True
    try:
        import items as I
        eq = m.a.call("equipment")
        oh = ((eq or {}).get("slots") or {}).get("off_hand")
        if isinstance(eq, dict) and eq.get("slots") is not None:
            inf = I.info(m.a, oh["id"]) if oh else None
            ok = bool(inf) and inf.get("class") == "armor" and inf.get("subclass_id") == 6
    except Exception:   # noqa: BLE001
        ok = True
    m.__dict__["_shield_cache"] = (now, ok)
    return ok


def maybe_interrupt(m, e):
    party = getattr(m, "_party", None)
    who = ((getattr(party, "plan", None) or {}).get("interrupter")) if party else None
    if who and who != m.name:
        return                                            # the playbook gave interrupts to someone else
    if is_caster(e) and e["distance"] <= 8:
        names = list(INTERRUPTS.get(m.cls, []))
        if "Shield Bash" in names and not _has_shield(m):
            # P470 复查：Shield Bash 要装备盾牌，没盾时服务器报 "main-hand weapon is the wrong type"
            # （04:31、09:05、20:31、20:41、21:10 共 6 次，和是否拾取枪无关：枪进的是 ranged 槽）
            names.remove("Shield Bash")
        n = try_cast(m, names, e["id"])
        if n:
            log(m.a, f"打断 {e['name']}：{n}")


_CC_CD_FALLBACK = {"Hammer of Justice": 60, "Gouge": 10, "Polymorph": 0, "Shackle Undead": 0}


def p576_retreating(m, party):
    """P576：撤退令有效期内（party._retreat 未过期，或自己登记的撤退点 _retreat_goal 未过期）不放变羊 / 群控抢动作。"""
    try:
        now = time.time()
        _rt = getattr(party, "_retreat", None) if party is not None else None
        if _rt and now < _rt[0]:
            return True
        _rg = getattr(m.a, "_retreat_goal", None)
        return bool(_rg and now < _rg[0])
    except Exception:   # noqa: BLE001
        return False


def control_adds(m, party, focus_id, ents):
    """Crowd control per the fight plan: only the member the playbook assigned, on the assigned add."""
    if p576_retreating(m, party):
        log_every_t(m, "p576cc", 20, "[P576] 撤退令有效，不放变羊 / 群控抢动作")   # P576：撤退中 5 次 Polymorph（17:28 / 17:48）
        return
    cc = party.__dict__.setdefault("cc", {})            # mob id → until
    now = time.time()
    plan = getattr(party, "plan", None) or {}
    mine = (plan.get("cc") or {}).get(m.name)
    if mine:
        tid, spell = mine
        tgt = next((e for e in ents if e["id"] == tid and hostile_alive(e)), None)
        mcd = m.__dict__.setdefault("_cd", {})
        if tgt and (tgt.get("level") or 99) <= (m.level or 0) - 8:
            tgt = None   # P325：灰怪不控制
        _pw = (m.st.get("power") or {})
        if tgt and _pw.get("type") == "mana" and _pw.get("pct", 100) < 10:
            tgt = None   # P344：法力不足 10% 时不派控制（14:39:25 / :33 两次 not enough power，白占时间、目标反复切换）
        if tgt and spell == "Gouge" and _behind_of(m, tgt):
            # 用户 2026-12-01「盗贼在能背后攻击的情况下，绝不绕到怪的前方」：Gouge 要正面，盗贼在背后时不放（也不绕过去）
            log_every_t(m, f"gouge_back:{tid}", 30, f"[站位] 在 {tgt['name']} 背后，不为 Gouge 绕到正面")
            tgt = None
        if tgt and cc.get(tid, 0) < now and m.spell(spell) and mcd.get(spell, 0) <= now:
            sp = m.spell(spell)
            r = m.a.call("cast", spell=sp["id"], target=tid)
            # P460：这里绕过 _cast_wait 直接发 cast，成功后 castgate 不知道公共冷却已开始，紧接着的 Fireball / Frostbolt
            # 预检放行、撞「spell not ready (on cooldown)」连败 3 次（18:28:34/:36 Polymorph 后 18:28:37 Fireball）。成功就补记 GCD
            if not (isinstance(r, dict) and r.get("error")):
                try:
                    import castgate as _cg
                    _cg.on_success(m, spell)
                except Exception:   # noqa: BLE001
                    pass
            if isinstance(r, dict) and "not ready" in str(r.get("error", "")).lower() \
                    and mcd.get(spell, 0) <= now - 30:
                # P182：Hammer of Justice 距上次成功施放已久（没有记录的冷却）还报 not ready (on cooldown)，
                # 多半是同一秒别的施法占着公共冷却。等 1.6 秒重发一次，再失败才记冷却退避
                time.sleep(1.6)
                r = m.a.call("cast", spell=sp["id"], target=tid)
                if not (isinstance(r, dict) and r.get("error")):
                    log(m.a, f"[P182] {spell} 第一次撞公共冷却，1.6 秒后重发成功")
                    try:
                        import castgate as _cg
                        _cg.on_success(m, spell)
                    except Exception:   # noqa: BLE001
                        pass
                # 第 34 轮小问题：冷却中：记下冷却，rolectl 分控这段时间不再派给他
                # 低优先级 bug：Gouge 在别处（输出循环）被用掉时，这里只记 10 秒就又被派，07:09–07:16 连续 3 次「没放出来」，退避至少 25 秒
                mcd[spell] = now + max(25, ((sp or {}).get("cooldown_ms") or 15000) / 1000)
            if "immune" in str(r).lower():
                _IMMUNE_SEEN.setdefault(tgt["name"], set()).add(spell)
                log(m.a, f"{tgt['name']} 免疫 {spell}，以后不再尝试")
            elif isinstance(r, dict) and r.get("error") and any(
                    k in str(r).lower() for k in ("facing", "out_of_range", "range")):
                # 潜行者小问题（第 10 轮）：Gouge 要正面近身，潜行者被摆在背后时连续失败十几次。
                # 同一只怪失败 2 次就本场不再按分工控制它
                fails = party.__dict__.setdefault("_cc_fail", {})
                # P180：10:41:07 Hammer of Justice 在 59.9 码外放，ERR out of range 后整场放弃。超距时先走近再重试，
                # 同一只怪最多走近 3 次，走近次数不算失败
                _rng = {"Hammer of Justice": 10}.get(spell, 30)
                _walks = party.__dict__.setdefault("_cc_walk", {})
                if "range" in str(r).lower() and tgt.get("pos") and (tgt.get("distance") or 0) > _rng \
                        and _walks.get(tid, 0) < 3:
                    _walks[tid] = _walks.get(tid, 0) + 1
                    log(m.a, f"[P180] 按分工控制 {tgt['name']}：{spell} 超距（{round(tgt.get('distance') or 0)} 码），先走近再放")
                    try:
                        from lib import goto as _go
                        _go(m.a, tgt["pos"][0], tgt["pos"][1], tgt["pos"][2], tol=max(3, _rng - 2), timeout=8, max_legs=1)
                    except Exception:   # noqa: BLE001
                        pass
                    return
                fails[tid] = fails.get(tid, 0) + 1
                if fails[tid] >= 2:
                    cc[tid] = now + 60
                    log(m.a, f"按分工控制 {tgt['name']}：{spell} 连续失败（{str(r.get('error'))[:40]}），本场不再尝试")
            elif not (isinstance(r, dict) and r.get("error")):
                dur = dict(CC_SPELLS.get(m.cls, [])).get(spell, 8)
                cc[tid] = now + dur
                cdms = (sp or {}).get("cooldown_ms") or 0
                # 第 61 轮：技能书没带 cooldown_ms 时成功后不记冷却，30 秒后又被派（07:41:35 Gouge、07:42:05 Hammer of Justice
                # 都是「spell not ready (on cooldown)」）。没有就按常见冷却兜底
                cdms = cdms or _CC_CD_FALLBACK.get(spell, 0) * 1000
                if cdms:
                    mcd[spell] = now + cdms / 1000
                log(m.a, f"按分工控制 {tgt['name']}（#{str(tgt['id'])[-4:]}）：{spell}（{dur}s）")   # P345 诊断
            else:                                         # P108：其它失败原来不留记录，查不出变羊为什么晚了十几秒
                try:
                    from brain import log_every as _le
                    _le(m.a, f"ccfail:{tid}", 30, f"按分工控制 {tgt['name']}：{spell} 没放出来（{str(r.get('error'))[:60]}）")
                except Exception:   # noqa: BLE001
                    pass
        return
    if plan.get("cc") is not None and m.cls != "mage":
        return                                            # plan exists and gives us no CC job
    # P325：灰怪（比自己低 8 级以上）几下就死，不值得变羊（12:00–12:14 对 lv5 Mangy Wolf 连续 Polymorph，队伍 16–17 级）
    adds = [e for e in ents if hostile_alive(e) and e["id"] != focus_id and e["distance"] < 30
            and (e.get("aggressive") or e["distance"] < 10)
            and (e.get("level") or 99) > (m.level or 0) - 8]
    if not adds:
        return
    # Frost Nova when 2+ mobs are on top of the mage
    near = [e for e in ents if hostile_alive(e) and e["distance"] < 9]
    if m.cls == "mage" and sum(1 for e in near if cc_allowed(e["name"], "Frost Nova")) >= 2:
        if try_cast(m, ["Frost Nova"]):
            log(m.a, "冰霜新星控制近身的怪，后撤")
            p = m.pos
            m.a.call("move_to", x=p[0] + 8, y=p[1] + 8, z=p[2])
            return
    for spell, dur in CC_SPELLS.get(m.cls, []):
        if not m.spell(spell):
            continue
        free = [e for e in adds if cc.get(e["id"], 0) < now and cc_allowed(e["name"], spell)]
        if not free:
            continue                       # nobody this spell can affect — try the next CC
        if spell == "Gouge":
            free = [e for e in free if not _behind_of(m, e)]    # 用户 2026-12-01：背后的怪不为 Gouge 绕到正面
            if not free:
                continue
        tgt = max(free, key=lambda e: ((e.get("level") or 0), (e.get("hp") or {}).get("pct", 100)))
        sp = m.spell(spell)
        r = m.a.call("cast", spell=sp["id"], target=tgt["id"])
        if "immune" in str(r).lower():
            _IMMUNE_SEEN.setdefault(tgt["name"], set()).add(spell)
            log(m.a, f"{tgt['name']} 免疫 {spell}，以后不再尝试")
            continue
        if not (isinstance(r, dict) and r.get("error")):
            cc[tgt["id"]] = now + dur
            log(m.a, f"控制 {tgt['name']}（#{str(tgt['id'])[-4:]}）：{spell}（{dur}s）")   # P345：带上怪 id 末 4 位，区分「同一只重复变羊」和「同名的另一只」
            return


# ---------------- the fight ----------------
# ---------------- 坦克抢仇恨 / 盗贼闷棍（用户 2026-11-20） ----------------
# 有的怪会清空仇恨，转去打远程和治疗。坦克不按冷却乱放嘲讽，只在「有怪在打别的队友」时才放：
#   战士 Taunt（没有就 Mocking Blow），圣骑士没有嘲讽，直接换目标去打那只怪。同一只怪 TAUNT_GAP 秒内只抢一次。
TAUNT_GAP = 8
# 水域区域（湖框）搬到 domains/world/zones.py（阶段 2）；外部访问经末尾 __getattr__ 转发

# 用户 2026-11-21「进战延迟」：远程还没进战时先放的瞬发技能
OPENER_INSTANT = {"priest": ("Shadow Word: Pain",), "mage": ("Fire Blast",), "warlock": ("Corruption",)}
TAUNTS = {"warrior": ["Taunt", "Mocking Blow"]}


def _is_tank(m, party):
    try:
        import rolectl as RC
        return RC.ensure_roles(party).get(m.name) == "tank"
    except Exception:   # noqa: BLE001
        return False


def tank_guard(m, party, eid, ents):
    """坦克：找正在打非坦克队友、离自己 30 码内的怪。有就嘲讽或换目标打它，返回新的目标 id；没有返回 None。"""
    if party is None or len(party.members) < 2 or not _is_tank(m, party):
        return None
    vis = {e["id"]: e for e in ents if e.get("alive", True)}
    loose = []
    for x in party.members:
        if x is m:
            continue
        for a in x.st.get("attacker_details") or []:
            e = vis.get(a.get("id"))
            if e and e.get("distance", 99) <= 30 and not is_bad(e["id"]):
                # P190：打队友的是 ≥队伍最低 +8 级的怪（Vultros 26 级）：别换目标把仇恨拉回来（12:58–12:59 战士 6 次，随后阵亡）
                try:
                    _mn = min(p.level for p in party.members if p.level)
                    if (e.get("level") or 0) >= _mn + 8:
                        continue
                except Exception:   # noqa: BLE001
                    pass
                loose.append((x, e))
    if not loose:
        return None
    try:      # P904：撤退令（含队长喊的全队撤、自己的 _no_attack_until / _retreat_goal）有效期内不 Taunt / 不换目标拉仇恨，只撤
        import watch as _W904
        if _W904.party_retreat_active(m, party) or _W904.retreat_active(m):
            log_every_t(m, "p904taunt", 20, "[P904] 撤退令有效，坦克不 Taunt / 不换目标拉仇恨，先撤")
            return None
    except Exception:   # noqa: BLE001
        pass
    hits = m.__dict__.setdefault("_taunt_t", {})
    # 先救治疗和血少的
    x, e = min(loose, key=lambda t: (t[0].cls != "priest", t[0].st.get("hp_pct", 100)))
    now = time.time()
    if now - hits.get(e["id"], 0) < TAUNT_GAP:
        return e["id"] if e["id"] != eid else None
    hits[e["id"]] = now
    names = [n for n in TAUNTS.get(m.cls, []) if m.spell(n)]
    if m.cls == "warrior" and "Taunt" in names and m.spell("Defensive Stance"):
        # P222：Taunt 只能在防御姿态放（code 86 ONLY_SHAPESHIFT，02:18 起 120 次）；战士一直站战斗姿态，坦克先切防御姿态
        # （Overpower 只能在战斗姿态，本来就是 REACTIVE 退避技能；Revenge 反而要防御姿态）
        if "Defensive Stance" not in C._aura_names(m.st) and m.cast("Defensive Stance"):
            log(m.a, "[P222] 坦克战士切防御姿态（Taunt 只能在防御姿态放）")
    if m.cls == "warrior" and names:
        # P395：Taunt 只能防御姿态、Mocking Blow 只能战斗姿态。按当前姿态只试对得上的那个，
        # 否则另一个必报 code 86（02:36:27、02:38:22 各 1 次，还触发 10 秒暂停把真能放的技能一起拦掉）
        try:
            _au = C._aura_names(m.st)
            if "Defensive Stance" in _au:
                names = [n for n in names if n != "Mocking Blow"]
            elif "Battle Stance" in _au:
                names = [n for n in names if n != "Taunt"]
        except Exception:   # noqa: BLE001
            pass
    used = try_cast(m, names, e["id"]) if names else None
    m.a.call("attack", target=e["id"])
    log(m.a, f"{e['name']} 在打 {x.name}（{x.st.get('hp_pct')}%），"
             + (f"用 {used} 把仇恨拉回来" if used else "换目标打它把仇恨拉回来"))
    return e["id"]


SAP_R = 18            # 拉怪目标附近这么远内的其他人形怪先闷棍
_HUMANOID = {}


def _humanoid(name):
    if name not in _HUMANOID:
        try:
            import sqlite3
            import os as _os
            db = sqlite3.connect(f"file:{_os.path.join(_os.path.dirname(__file__), '..', 'data', 'classic.db')}?mode=ro",
                                 uri=True)
            r = db.execute("SELECT CreatureType FROM creature_template WHERE name=? LIMIT 1", (name,)).fetchone()
            _HUMANOID[name] = bool(r and r[0] == 7)
        except Exception:   # noqa: BLE001
            _HUMANOID[name] = False
    return _HUMANOID[name]


def rogue_sap(party, target, ents):
    """开战前：队里的盗贼潜行过去，把拉怪目标旁边（SAP_R 码内）没进战斗的另一只人形怪闷棍掉，
    免得开打时它加进来，坦克拉不住、队友被打死。成功返回被闷棍的怪 id（这只怪随后 25 秒不打）。"""
    if party is None or not target:
        return None
    r = next((x for x in party.members if x.cls == "rogue" and x.level >= 10 and not x.st.get("combat")
              and (x.st.get("life") or {}).get("state", "alive") == "alive"), None)
    if not r or not r.spell("Sap") or not r.spell("Stealth"):
        return None
    tp = target.get("pos")
    adds = [e for e in ents if e.get("id") != target.get("id") and e.get("kind") == "creature" and e.get("alive", True)
            and e.get("reaction") == "hostile" and tp and dist(e["pos"], tp) <= SAP_R and _humanoid(e.get("name", ""))
            and (e.get("hp") or {}).get("pct", 100) == 100 and not is_bad(e["id"])]
    if not adds:
        return None
    # 用户 2026-12-01「副本精英怪，成堆，盗贼是可以闷棍开场的」：成堆时先闷精英 / 等级最高的那只，同档再挑最近的
    a = min(adds, key=lambda e: (0 if e.get("elite") else 1, -(e.get("level") or 0), dist(e["pos"], tp)))
    if not r.lock.acquire(timeout=5):                 # 盗贼线程这时别自己去打（会破潜行）
        return None
    try:
        return _sap(r, a, tp)
    finally:
        r.lock.release()


def _sap(r, a, tp):
    if not r.cast("Stealth"):
        return None
    log(r.a, f"潜行过去闷棍 {a['name']}（离拉怪目标 {round(dist(a['pos'], tp))} 码），免得开打时它加进来")
    bx, by, bz = behind_point(a, d=3)
    r.a.call("move_to", x=bx, y=by, z=bz)
    t0 = time.time()
    tries = 0
    while time.time() - t0 < 20:
        time.sleep(0.8)
        e = next((o for o in r.look(limit=30) if o["id"] == a["id"]), None)
        if not e or (isinstance(e.get("target"), dict) and e["target"].get("name")):
            return None                               # 怪没了 / 已经进战，闷不了
        # 原来 9 码就放：Sap 射程 5 码，08:54 等多次「先走近再放」/ 失败。怪会走动，每轮按它的新位置重走背后点，4.5 码内才放
        if e.get("distance", 99) <= 4.5:
            ok = try_cast(r, ["Sap"], a["id"])
            if ok:
                SAPPED[a["id"]] = time.time() + 25
                log(r.a, f"闷棍 {a['name']} 成功（25 秒内不打它）")
                return a["id"]
            tries += 1
            if tries >= 2:
                return None
        bx, by, bz = behind_point(e, d=2.5)
        r.a.call("move_to", x=bx, y=by, z=bz)
    return None


SAPPED = {}            # 怪 id → 到期时间：闷棍中的怪不选、不打
# P98：没有治疗的队伍暂时不拉的怪（太远 / 旁边还有怪 / 在死亡点旁）：怪 id → 到期时间，热重载保留
AVOID = globals().get("AVOID") or {}
HEAL_CLS = set(C.HEALS)          # 有这些职业的队伍算「有治疗」
TANK_DOWN_ADDS = 2               # P99 第 2 条：坦克倒下后身边这么多只怪就脱离


def sapped(eid):
    return SAPPED.get(eid, 0) > time.time()


def tank_down_bail(m, party, st, ents):
    """P99 第 2 条：B（战士 + 法师，没有治疗）11:24 / 11:39 战士死后，法师留在原地被剩下的 2–3 只怪打死。
    队里没有治疗、近战都死了、自己是远程且 10 码内有 ≥2 只攻击者：法师先放冰霜新星，
    然后背离这些怪跑 35 码（每 60 秒最多一次）。返回 True 表示这一场结束。"""
    if party is None or m.cls in MELEE or len(party.members) < 2:
        return False
    if any(x.cls in HEAL_CLS for x in party.members):
        return False
    melee = [x for x in party.members if x is not m and x.cls in MELEE]
    if not melee or any((x.st.get("life") or {}).get("state", "alive") == "alive" for x in melee):
        return False
    att = [a for a in st.get("attacker_details") or [] if (a.get("distance") or 99) <= 10]
    if len(att) < TANK_DOWN_ADDS:
        return False
    now = time.time()
    if now - getattr(m, "_bail_t", 0) < 60:
        return False
    m._bail_t = now
    nova = m.cls == "mage" and try_cast(m, ["Frost Nova"])
    ids = {a.get("id") for a in att}
    pts = [e["pos"] for e in ents if e.get("id") in ids and e.get("pos")]
    p = m.pos
    if pts:
        cx, cy = sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts)
        dx, dy = p[0] - cx, p[1] - cy
        d = math.hypot(dx, dy) or 1.0
        tx, ty = p[0] + dx / d * 35, p[1] + dy / d * 35
    else:
        tx, ty = p[0] + 25, p[1] + 25
    log(m.a, f"[脱离] 坦克 {'/'.join(x.name for x in melee)} 倒下，身边还有 {len(att)} 只怪，"
             f"{'冰霜新星后' if nova else ''}后撤 35 码")
    m.a.call("move_to", x=tx, y=ty, z=p[2])
    time.sleep(4)
    return True


def mage_close_defense(m, party, focus_id, ents, st):
    """用户 2026-11-20：法师被怪近身时——
    1. 这只怪是刚脱离控制（我们变过羊 / 冻过它）走过来的、又能变羊：再放变羊控住它；
    2. 否则冰霜新星冻住近身的怪，背离它们后撤（MCP 没有跳跃，Blink 低等级也还没学，用走代替跳开），
       移动中放瞬发的火焰冲击（瞬发不受移动打断），站稳后回到寒冰箭。
    返回 True 表示这一轮已经处理（调用方 continue）。"""
    if m.cls != "mage":
        return False
    now = time.time()
    near = [e for e in ents if hostile_alive(e) and e.get("distance", 99) < 8
            and ((e.get("target") or {}).get("name") == m.name
                 or any(a.get("id") == e["id"] for a in st.get("attacker_details") or []))]
    if not near:
        return False
    # P464：tank_down_bail 刚下过撤退令（20 秒内）、队里没有坦克了：不再进变羊 / 冰环近身分支（20:12:09 后撤，
    # 20:12:11 又「脱离控制走过来，再变羊」，原地死在坦克死亡点 2 码内），继续背离近身怪走
    if now - getattr(m, "_bail_t", 0) < 20:
        try:
            cx = sum(e["pos"][0] for e in near if e.get("pos")) / max(1, len([e for e in near if e.get("pos")]))
            cy = sum(e["pos"][1] for e in near if e.get("pos")) / max(1, len([e for e in near if e.get("pos")]))
            dx, dy = m.pos[0] - cx, m.pos[1] - cy
            dd = math.hypot(dx, dy) or 1.0
            log_every_t(m, "p464", 5, f"[P464] 撤退令生效中，{len(near)} 只怪近身，不变羊 / 冰环，继续后撤")
            m.a.call("move_to", x=m.pos[0] + dx / dd * 25, y=m.pos[1] + dy / dd * 25, z=m.pos[2])
            time.sleep(1.5)
            return True
        except Exception:   # noqa: BLE001
            pass
    cc = (party.__dict__.setdefault("cc", {}) if party is not None else m.__dict__.setdefault("_cc_self", {}))
    hist = m.__dict__.setdefault("_cc_hist", {})              # mob id → 最近一次被我们控制的时间
    for k, until in cc.items():
        hist[k] = max(hist.get(k, 0), until)
    # 1. 脱离控制走过来的：能变羊就再变
    if m.spell("Polymorph") and not p576_retreating(m, party):     # P576：撤退中不再变羊
        broke = [e for e in near if e["id"] != focus_id and now - hist.get(e["id"], 0) < 90
                 and cc.get(e["id"], 0) <= now + 1 and cc_allowed(e["name"], "Polymorph")]
        if broke and m.__dict__.get("_cd", {}).get("Polymorph", 0) <= now:
            tgt = broke[0]
            if m.cast("Polymorph", tgt["id"]):                # _cast_wait 会等完 1.5 秒读条（含被打推迟）
                cc[tgt["id"]] = now + 20
                hist[tgt["id"]] = now + 20
                log(m.a, f"[近身] {tgt['name']} 脱离控制走过来，再变羊")
                return True
    # 2. 冰霜新星 → 后撤 → 移动中火焰冲击
    if not any(cc_allowed(e["name"], "Frost Nova") for e in near):
        return _mage_blink_away(m, near, "冰霜新星对这些怪无效")
    if not try_cast(m, ["Frost Nova"]):
        return _mage_blink_away(m, near, "冰霜新星冷却中")
    for e in near:
        cc[e["id"]] = max(cc.get(e["id"], 0), now + 8)       # 冻住 8 秒；之后它再走过来算「脱离控制」
        hist[e["id"]] = now + 8
    p = m.pos
    cx = sum(e["pos"][0] for e in near) / len(near)
    cy = sum(e["pos"][1] for e in near) / len(near)
    dx, dy = p[0] - cx, p[1] - cy
    dd = math.hypot(dx, dy) or 1.0
    tx, ty = p[0] + dx / dd * 15, p[1] + dy / dd * 15
    # 用户 2026-11-20：冻住后背对怪往后跑，跑起来后起跳，空中转身对着怪放瞬发，落地接着跑完，再停下读条寒冰箭
    m.a.call("move_to", x=tx, y=ty, z=p[2])                    # 1. 背离怪跑
    time.sleep(0.8)                                            #    先跑开几码再跳
    # 用户 2026-11-25「法师有没有学会使用闪现」：冻住后背着怪跑起来（面朝外）再闪现，一次拉开 20 码，比跑 15 码远得多
    blinked = bool(m.spell("Blink")) and bool(try_cast(m, ["Blink"]))
    jumped = False if blinked else _try_jump(m)                #  2. 起跳（MCP 下一版才有，没有就照跑）
    fb = None
    tgt = focus_id if any(e["id"] == focus_id for e in near) else near[0]["id"]
    if m.spell("Fire Blast") and m.__dict__.get("_cd", {}).get("Fire Blast", 0) <= time.time():
        if jumped:
            time.sleep(0.15)                                   #    到空中
        try:
            m.a.call("face", target=tgt)                       # 3. 空中转身对着怪
        except Exception:   # noqa: BLE001
            pass
        fb = try_cast(m, ["Fire Blast"], tgt)                  # 4. 瞬发火焰冲击（瞬发不受移动打断）
        if fb:
            m._last_rot = "Fire Blast"
    if jumped:
        time.sleep(0.5)                                        # 5. 落地
    m.a.call("move_to", x=tx, y=ty, z=p[2])                    # 6. 转身后接着跑完剩下的距离
    log(m.a, f"[近身] 冰霜新星冻住 {'、'.join(e['name'] for e in near)}，后撤 15 码"
             + ("，闪现拉开 20 码" if blinked else "")
             + ("，跳起空中转身火焰冲击" if jumped and fb else "，跳开" if jumped else "")
             + ("，边跑边火焰冲击" if fb and not jumped else ""))
    time.sleep(1.2)                                            # 跑完再读条寒冰箭（读条中移动会被取消）
    return True


_JUMP = globals().get("_JUMP", {"ok": None, "t": 0.0})


def _mage_blink_away(m, near, why):
    """冰霜新星用不了（冷却 / 对这些怪无效）时：背离近身的怪跑起来（面朝外）再闪现拉开 20 码。
    没学闪现（20 级才学）或闪现冷却中返回 False（调用方照原来的处理）。"""
    if not m.spell("Blink") or m.__dict__.get("_cd", {}).get("Blink", 0) > time.time():
        return False
    pts = [e["pos"] for e in near if e.get("pos")]
    if not pts:
        return False
    p = m.pos
    cx, cy = sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts)
    dx, dy = p[0] - cx, p[1] - cy
    dd = math.hypot(dx, dy) or 1.0
    tx, ty = p[0] + dx / dd * 30, p[1] + dy / dd * 30
    m.a.call("move_to", x=tx, y=ty, z=p[2])                  # 先背着怪跑起来，人面朝外
    time.sleep(0.4)
    if not try_cast(m, ["Blink"]):
        return False
    log(m.a, f"[近身] {why}，{'、'.join(e['name'] for e in near)} 近身：背着怪闪现拉开距离")
    time.sleep(1.0)                                           # 落地后再读条
    return True


def _try_jump(m):
    """MCP 还没有跳跃接口（用户说下一版加）。有了就调用；没有（未知工具 / 报错）就 30 分钟内不再试。
    接口名先按 jump 猜，参数为空；上线后按它的说明（tools/list）再对一下参数。"""
    if _JUMP["ok"] is False and time.time() - _JUMP["t"] < 1800:
        return False
    try:
        r = m.a.call("jump")
        ok = not (isinstance(r, dict) and r.get("error"))
    except Exception:   # noqa: BLE001
        ok = False
    if ok and _JUMP["ok"] is not True:
        log(m.a, "[近身] MCP 跳跃接口可用了，后撤时会跳开")
    _JUMP.update(ok=ok, t=time.time())
    return ok


def fight(m, eid, timeout=75, party=None):
    rec = {"t0": time.time(), "hp0": m.st.get("hp_pct", 100), "lost": 0, "last": m.st.get("hp_pct", 100),
           "target": None, "mob_level": None}
    ok = False
    swap = None
    if is_bad(eid):
        return False                                    # P34：已标为够不到的怪不再开打、不再计数
    try:
        ents0 = m.look(limit=40)
        rec["dsnap"] = DEC.fight_start(m, eid, ents0, party)   # Decider D1/D2 训练数据：开打前的快照
        e0 = next((x for x in ents0 if x["id"] == eid), None)
        if e0:
            swap = train_weapon_start(m, e0, m.st)      # 简单的怪：顺便练武器熟练度
    except Exception:   # noqa: BLE001
        swap = None
    m._train_prev = swap                            # P31 第 3 条：战斗中情况变坏时 _fight 会提前换回主武器
    m._fighting = True                              # 队长的 start_follow 看到就不给他开跟随（会打断读条）
    try:
        ok = _fight(m, eid, timeout, party, rec)
        # P34：一次都没看到这只怪（不在视野）不算「没打下来」
        if rec.get("target") and not rec.get("unreachable") and note_result(eid, ok, rec.get("engaged")):
            log(m.a, f"{rec.get('target') or eid} 连续 2 场没打下来也没交上手，{BAD_TARGET_S // 60} 分钟内不选它")
        if rec.get("target"):
            GHOST_FAILS.pop(eid, None)
        elif not ok:
            # P230：这只怪正贴在别的队员身上（≤6 码）打他，说明不是残留攻击者，只是我离得远看不到：不计数
            _real = party is not None and any(
                x is not m and str(a.get("id")) == str(eid) and (a.get("distance") or 99) <= 6
                for x in party.members for a in (x.st.get("attacker_details") or []))
            if _real:
                return ok
            # P66：服务器的 attacker_details 一直挂着一只视野里没有的怪（11-19 18:35 起 B 的 Frostmane Troll
            # …913，看不到也打不到），队长「过去帮忙」、法师 defend 都对着它空转了 50 分钟。
            # 一次都没在视野里看到它就结束的场次连续 2 次 → 当成残留攻击者，60 分钟不管它
            GHOST_FAILS[eid] = GHOST_FAILS.get(eid, 0) + 1
            # P831：自己 10 秒内血量在降（≥5 个百分点）说明有怪真在打我（远程怪站在我没看到的位置），不标 bad
            try:
                _hh = [h[1] for h in getattr(m, "_hp_hist", []) if time.time() - h[0] <= 10]
                _hp = (m.st or {}).get("hp_pct")
                if GHOST_FAILS[eid] >= 2 and _hh and _hp is not None and max(_hh) - _hp >= 5:
                    GHOST_FAILS[eid] = 1
                    log_every_t(m, f"p831:{eid}", 30, f"[P831] 攻击者 {eid} 看不到但我 10 秒内掉血 {round(max(_hh) - _hp)}%，不标成残留")
            except Exception:   # noqa: BLE001
                pass
            # P834：同名怪还在我 40 码内（视野里有）说明这只是被别的同名怪遮住 / 换了 id，不是残留，不标 bad（00:37:31 标了两只 Cave Stalker，25 秒后被同名怪围死）
            try:
                if GHOST_FAILS[eid] >= 2 and party is not None:
                    _nm = next((a.get("name") for x in party.members for a in (x.st.get("attacker_details") or [])
                                if str(a.get("id")) == str(eid) and a.get("name")), None)
                    _same = [x for x in (m.look(limit=60) or []) if _nm and x.get("name") == _nm and x.get("id") != eid
                             and (x.get("distance") or 99) <= 40]
                    if _same:
                        GHOST_FAILS[eid] = 1
                        log_every_t(m, f"p834:{eid}", 30, f"[P834] 攻击者 {eid}（{_nm}）看不到，但 40 码内还有 {len(_same)} 只同名怪，不标成残留")
            except Exception:   # noqa: BLE001
                pass
            if GHOST_FAILS[eid] >= 2:
                GHOST_FAILS.pop(eid, None)
                mark_bad(eid)
                BAD_TARGETS[eid] = time.time() + 3600      # 残留攻击者不会自己好：1 小时
                log(m.a, f"攻击者 {eid} 连续 2 次在视野里看不到（服务器残留的攻击者），60 分钟内不管它")
        return ok
    finally:
        m._fighting = False
        if party is not None and m is getattr(party, "leader", None):
            # 用户 2026-11-21「人物都在发呆」：队长「过去帮忙」走的是这里不是 hunt，战斗中「按击杀顺序换集火目标」
            # 写进 party.target 后没人清，队员 4 分钟一直「看不到队长的集火目标」。队长这场打完就清掉
            party.target = None
        try:
            train_weapon_end(m, getattr(m, "_train_prev", None))
            m._train_prev = None
        except Exception:   # noqa: BLE001
            pass
        try:
            stats.record_fight(m, eid, rec, ok)
            if not rec.get("target"):
                # P175：按原因分开计数（kpi 之前把两种混成「没在视野」）：怪已被队友先打死 / 真的没看到
                _k = "_nostat_dead" if rec.get("dead_on_arrival") else "_nostat_unseen"
                setattr(m, _k, getattr(m, _k, 0) + 1)
                if time.time() - getattr(m, "_nostat_t", 0) > 300:
                    m._nostat_t = time.time()
                    if rec.get("dead_on_arrival"):
                        log(m.a, f"[统计] 这场不记：怪 {eid} 开打前已被队友打死，我没参与"
                                 f"（累计：队友先杀 {getattr(m, '_nostat_dead', 0)} / 没看到 {getattr(m, '_nostat_unseen', 0)}）")
                    else:
                        log(m.a, f"[统计] 这场没记：一直没在视野里看到目标 {eid}（ok={ok}）"
                                 f"（累计：队友先杀 {getattr(m, '_nostat_dead', 0)} / 没看到 {getattr(m, '_nostat_unseen', 0)}）")
        except Exception as ex:   # noqa: BLE001 — stats must never break combat
            log(m.a, "stats error:", repr(ex)[:100])
        DEC.fight_end(m, eid, rec, ok)
        try:                                        # 用户 2026-11-21：记每种怪从挨第一下到死几秒，给「分头打怪」判断
            # P349：灰怪（等级 < 队伍最低级 −5）不记进「几下就死」统计，否则 lv5–6 的灰怪 6 秒内死会反复触发分头打怪
            _ml = rec.get("mob_level")
            _grey = bool(_ml) and party is not None and _ml < min((x.level or 99) for x in party.members) - 5
            if party is not None and ok and rec.get("target") and rec.get("t_hit") and rec.get("t_end") and not _grey:
                fk = party.__dict__.setdefault("_kill_s", {})
                v = fk.setdefault(rec["target"], [])
                v.append((time.time(), rec["t_end"] - rec["t_hit"], rec.get("mob_level")))
                del v[:-6]
        except Exception:   # noqa: BLE001
            pass


# ---------------- 盗贼潜行开场（用户 2026-11-23「做盗贼潜行开场：战士拉到仇恨后再 Garrote」）----------------
# 原来盗贼只在 rogue_sap 里为了闷棍用潜行，开怪都是正面冲上去。现在：坦克（战士）已经拉到仇恨（怪在打坦克）、
# 盗贼脱战、身边怪不多、怪还有血时，盗贼先 Stealth 绕到怪背后用 Garrote（流血 + 沉默，仇恨低），再接正常循环（Backstab 等）。
# 坦克还没拉到时最多等 SO_WAIT_S 秒，等不到就照原来的打法冲上去，不耽误输出。每场最多试一次。
SO_WAIT_S = 6
SO_MAX_D = 25            # 离怪这么远内才潜行过去（潜行移动慢）
SO_MIN_MOB_HP = 50       # 怪血量低于这个就不绕了，直接打
SO_MIN_ENERGY = 50       # Garrote 一级的能量消耗
SO_CROWD = 2             # 目标 15 码内还有这么多只别的敌对怪就是群怪，不玩潜行
SO_ENERGY = {"Garrote": 50, "Ambush": 60, "Cheap Shot": 60}   # 各开场技一级的能量


def rogue_stealth_open(m, party, e, st, ents, eid, t0, rec):
    """返回 "wait"（等坦克拉仇恨，原地不动）、"done"（Garrote 放出去了）或 None（不适用 / 失败，走正常开怪）。"""
    try:
        if m.level < 14 or rec.get("so_tried") or not m.spell("Stealth") or not m.spell("Garrote"):
            return None
        if st.get("combat") or st.get("attacker_details") or (st.get("hp_pct") or 100) < 70:
            return None
        if e.get("pos") is None:
            return None
        # 用户 2026-12-01「打精英怪，盗贼应该多用打晕到控制技能」：精英原来不潜行开场；学了 Cheap Shot（26 级）后
        # 精英改用 Cheap Shot 开场（晕 4 秒、2 星），没学就照旧不潜行开场
        # 用户 2026-12-01「潜行后开局是否有额外的攻击手段可以提升 DPS 的，都要用上」：按顺序选开场技
        #   精英 + 学了 Cheap Shot（26 级）→ Cheap Shot（晕 4 秒、2 星，控制优先）
        #   主手是匕首 + 学了 Ambush（18 级）→ Ambush（250% 武器伤害，开场伤害最高）
        #   其余 → Garrote（流血）；精英没学 Cheap Shot 时也用 Garrote / Ambush，不再跳过潜行开场
        _op = "Garrote"
        if e.get("elite") and m.spell("Cheap Shot") and cc_allowed(e.get("name", ""), "Cheap Shot"):
            _op = "Cheap Shot"
        elif m.spell("Ambush") and C.mh_is_dagger(m, time.time()):
            _op = "Ambush"
        hpm = (e.get("hp") or {}).get("pct", 100)
        d = e.get("distance") or 99
        if hpm < SO_MIN_MOB_HP or d > SO_MAX_D:
            return None
        pw = st.get("power") or {}
        _need = SO_ENERGY.get(_op, SO_MIN_ENERGY)
        if pw.get("type") == "energy" and (pw.get("cur") or 0) < _need:
            if _op != "Garrote" and (pw.get("cur") or 0) >= SO_MIN_ENERGY:
                _op = "Garrote"                       # 能量不够 60 就退回 Garrote，不错过开场
            else:
                return None
        # 用户 2026-12-01「副本精英怪成堆」：已被闷棍的、已经在打队友的怪不算「群怪」——潜行开场不会多拉它们
        _pn = {x.name for x in party.members} if party is not None else set()
        others = [o for o in ents if hostile_alive(o) and o["id"] != eid and o.get("pos") and dist(o["pos"], e["pos"]) <= 15
                  and not sapped(o["id"])
                  and not ((o.get("target") or {}).get("name") in _pn if isinstance(o.get("target"), dict) else False)]
        if len(others) >= SO_CROWD:
            return None
        import rolectl as RC
        roles = RC.ensure_roles(party) if party is not None else {}
        tank = next((n for n, r in roles.items() if r == "tank"), None)
        tgt = e.get("target")
        tname = tgt.get("name") if isinstance(tgt, dict) else None
        if tank and tank != m.name and tname != tank:
            return "wait" if time.time() - t0 < SO_WAIT_S else None
        rec["so_tried"] = True
        if "Stealth" not in C._aura_names(st) and not m.cast("Stealth"):
            return None
        log(m.a, f"[潜行开场] {tank or '队友'} 已拉到 {e['name']}，潜行绕到背后 {_op}（{round(d)} 码，怪 {hpm}% 血）")
        t1 = time.time()
        cur = e
        while time.time() - t1 < 8:
            bx, by, bz = behind_point(cur, d=2)
            m.a.call("move_to", x=bx, y=by, z=bz)
            time.sleep(0.7)
            cur = next((o for o in m.look(limit=40) if o["id"] == eid), None)
            if not cur or not cur.get("alive", True):
                return None
            if (cur.get("distance") or 99) <= 5:
                # 15:57 第一次：刚放完 Stealth 立刻 Garrote 撞公共冷却（「Garrote（公共冷却）」），所以最多重试 3 次、间隔 0.7 秒
                for _try in range(3):
                    _got = try_cast(m, [_op, "Garrote"] if _op != "Garrote" else [_op], eid)
                    if _got:
                        _op = _got if isinstance(_got, str) else _op
                        log(m.a, f"[潜行开场] {_op} 命中 {cur['name']}")
                        m._combo_target = eid           # Cheap Shot 2 星，Ambush / Garrote 各 1 星
                        m._combo = 2 if _op == "Cheap Shot" else 1
                        return "done"
                    time.sleep(0.7)
                log(m.a, f"[潜行开场] {_op} 没放出来（{cur['name']} 在 {round(cur.get('distance') or 0, 1)} 码），改正常开打")
                return None
        log(m.a, f"[潜行开场] 8 秒没摸到 {cur['name']} 背后，改正常开打")
        return None
    except Exception as ex:   # noqa: BLE001
        if time.time() - getattr(m, "_so_err_t", 0) > 300:
            m._so_err_t = time.time()
            log(m.a, f"[潜行开场] 出错：{repr(ex)[:100]}")
        return None


def p1005_retreat_bail(m, party, st):
    """P1005：13:52:15 战士 m.fight(timeout=45)「协助」，13:52:17 队长喊全队撤，战斗循环里只有 P576 / P657 的「不放变羊 / 不换目标」，
    不会因撤退令退出，直到 13:52:47 死亡 28 秒没有任何移动（brain 的 retreatjoin 分支要等 fight 返回才轮到）。
    队员（非队长）在 party._retreat 有效、自己撤退令（_no_attack_until / _retreat_goal）未取消、离撤退点 >8 码、同图时返回 True，让 fight 立刻结束，
    下一 tick 走撤退跟随分支（goto 撤退点）。P576「hold」（脱离技能全冷却、原地等接怪）时不退出。期限：party._retreat 到期（≤30 秒）或走到撤退点即解除。出错返回 False。"""
    try:
        if party is None or m is party.leader:
            return False
        rt = getattr(party, "_retreat", None)
        now = time.time()
        if not rt or now >= rt[0] or m.map != 0:
            return False
        import watch as _W
        if not _W.retreat_active(m):
            return False                       # 自己的撤退令已被 P776 等取消（允许还手）
        if getattr(m, "_p576_last", None) == "hold" and now - getattr(m, "_p576_t", 0) < 10:
            return False
        if dist(m.pos, (rt[1], rt[2])) <= 8:
            return False
        import brain as _Bz
        if _Bz._p963_alone_inside(m, party) or _Bz._p966_in_dungeon(m) or _Bz._p969_no_follow(m, rt):
            return False
        log_every_t(m, "p1005bail", 20, f"[P1005] 撤退令有效（{rt[4]}），离撤退点 {round(dist(m.pos, (rt[1], rt[2])))} 码，退出战斗循环去撤退")
        return True
    except Exception:   # noqa: BLE001
        return False


def _fight(m, eid, timeout, party, rec):
    """Kill one entity with class-appropriate positioning, CC and interrupts."""
    t0 = time.time()
    opened = False
    # 开战前：有 buff 药剂 / 卷轴且身上没有对应效果就先用（每分钟最多查一次背包）
    if time.time() - getattr(m, "_prebuff_t", 0) > 60:
        m._prebuff_t = time.time()
        try:
            import materials as _MATb
            _MATb.pre_fight_buffs(m, m.st)
        except Exception as ex:   # noqa: BLE001
            log(m.a, "pre-fight buff error:", repr(ex)[:80])
    if m.cls == "paladin":
        # 吃喝时是坐着的，这时上 Seal 一律 code 62 失败；先跳过，站起来后技能循环里的 noseal 规则会补上
        auras = {a.get("name") if isinstance(a, dict) else str(a) for a in m.st.get("auras", [])}
        if not auras & {"Food", "Drink", "Food & Drink"}:
            m.cast("Seal of Righteousness")
    if getattr(m, "_following", True):
        m.a.call("stop_follow")        # 战斗开始就取消跟随：服务器的跟随会拖着人跑，打断施法/走位
        m._following = False
    last_move = 0
    prev_pos = None
    app = None                                      # P23：(时间, 距离) 走近进度检查点
    while time.time() - t0 < timeout:
        ents = m.look(limit=40)
        e = next((x for x in ents if x["id"] == eid), None)
        if not e or not e.get("alive", True):
            rec["t_end"] = time.time()
            rec["gone"] = e is None                   # 统计用：怪从视野消失（不是亲眼看到死亡）
            if e is not None and not opened and not rec.get("target"):
                rec["dead_on_arrival"] = True         # P175：第一次 look 怪就已经死了（队友先打死），这场不是我的战斗
            if e is not None or opened:
                m.kills += 1
                return True
            return False
        rec["target"], rec["mob_level"] = e["name"], e.get("level")
        m._cur_eid = eid                              # watch.scan：我是主坦克时队友按它判断「主坦克在打谁」
        if getattr(m, "_train_prev", None):
            # P31 第 3 条：练武器时被 2 只以上打、或血量 <60%，立刻换回主武器
            _st = m.st
            _n = len([a for a in _st.get("attacker_details") or [] if (a.get("distance") or 99) < 10])
            if _st.get("hp_pct", 100) < 60 or _n >= 2:
                log(m.a, f"练武器时情况变坏（血量 {_st.get('hp_pct')}%，{_n} 只在打），换回主武器")
                train_weapon_end(m, m._train_prev, force=True)   # P837：情况变坏立刻换回
                m._train_prev = None
        if party is not None and m is party.leader:
            try:
                import rolectl as RC
                plan = RC.update_plan(party, ents, eid)
                nf = plan.get("focus")
                if nf and nf != eid and any(x["id"] == nf and x.get("alive", True) for x in ents):
                    ne = next(x for x in ents if x["id"] == nf)
                    try:                                  # P100 第 1 条：换过去的怪满血没进战斗、在游荡高级怪范围内就不换
                        import brain as _Bz
                        if _Bz._avoid_pull(m, party, ne):
                            nf = None
                    except Exception:   # noqa: BLE001
                        pass
                if nf and nf != eid and time.time() - getattr(m, "_refocus_t", 0) < 2:
                    nf = None                             # 14:32:35 两个目标来回切，1 秒内换了 888 次：2 秒内最多换一次
                if nf and nf != eid:
                    m._refocus_t = time.time()
                    log(m.a, "按击杀顺序换集火目标")
                    eid = nf
                    party.target = nf
                    continue
            except Exception:   # noqa: BLE001
                pass
        st = m.status()
        hp = st.get("hp_pct", 100) or 0
        if hp < rec["last"]:
            rec["lost"] += rec["last"] - hp           # damage taken, in % of max HP
        rec["last"] = hp
        if st.get("life", {}).get("state") != "alive":
            return False
        if p1005_retreat_bail(m, party, st):            # P1005：队长喊撤后不再困在战斗循环里
            rec["bail"] = True
            return False
        if tank_down_bail(m, party, st, ents):          # P99 第 2 条
            rec["bail"] = True
            return False
        if _SW.breath_guard(m, st):
            continue
        if _SW.p809_shore_first(m, st):          # P809：水里被打血 <80% 先上岸再还手
            continue
        # P995：人在岸上、目标在水里（湖框或游过时记下水面的水域）且没在打我：不追下水（12-02 10:50 a5 协助打水里的 Bluegill 后溺水）
        if not st.get("swimming") and e.get("pos") and _ZN.mob_in_water(m.map, e["pos"]) \
                and not any(a.get("id") == eid for a in st.get("attacker_details") or []):
            log_every_t(m, "p995chase", 30, f"[P995] 目标 {e.get('name')} 在水里（z{round(e['pos'][2], 1) if len(e['pos']) > 2 and e['pos'][2] is not None else '?'}）"
                                            f"且没在打我，我在岸上，不追下水")
            rec["p995_wet"] = True
            return False
        d = e["distance"]
        now = time.time()
        hpm = (e.get("hp") or {}).get("pct", 100)
        if hpm < 100 and "t_hit" not in rec:          # 统计用：怪第一次掉血 = 真正开打
            rec["t_hit"], rec["hp_hit"] = now, hpm
        rec["hp_mob"] = hpm
        DEC.fight_tick(m, rec, st, e)                 # Decider D2：战斗中每 2 秒记一次血量
        DEC.combat_tick(m, party, st, e, ents, rec)   # Decider D4–D6：技能/跑位/控制/AOE 的全队快照
        if hpm < 100 or rec["lost"] > 0:
            rec["engaged"] = True
        # P23：怪在 10 码外、没掉血，每 8 秒检查一次距离；缩短不到 5 码就是走不过去
        # （矿洞上下层/墙后），直接结束这场并把这只怪标为 15 分钟不选
        if d <= 10 or rec.get("engaged") or st.get("attacker_details"):
            app = None
        elif app is None:
            app = (now, d)
        elif now - app[0] >= 8:
            if app[1] - d < 5:
                mark_bad(eid)
                rec["unreachable"] = True
                try:   # P398：够不到的怪所在点也记下来，「无任务，全队去刷 X」选点读这份黑名单（40 码内的刷怪点不选）
                    if party is not None and e.get("pos"):
                        _u = [u for u in party.__dict__.get("_unreach_pts", []) if u[2] > now]
                        _u.append((e["pos"][0], e["pos"][1], now + BAD_TARGET_S))
                        party._unreach_pts = _u[-30:]
                except Exception:   # noqa: BLE001
                    pass
                log(m.a, f"{e['name']} 走了 {round(now - app[0])} 秒距离只从 {round(app[1], 1)} 到 {round(d, 1)} 码，"
                         f"判定够不到，{BAD_TARGET_S // 60} 分钟内不选它")
                return False
            app = (now, d)
        if m.cls in MELEE:
            if m.cls == "rogue" and not opened:
                _so = rogue_stealth_open(m, party, e, st, ents, eid, t0, rec)
                if _so == "wait":
                    time.sleep(0.4)
                    continue
            import rolectl as _RC
            # 用户 2026-11-23：水中战斗一定浮在水面，不潜下去打（追怪时目标高度不低于水面；沉下去了先浮上来）
            _sz = _SW.surface_z(m)
            if _sz is not None and m.pos[2] < _sz - 1.5:
                m.a.call("move_to", x=m.pos[0], y=m.pos[1], z=_sz)
                log_every_t(m, "floatup", 20, f"[水中战斗] 沉到水面下 {round(_sz - m.pos[2], 1)} 码，先浮到水面再打")
            _tn0 = (e.get("target") or {}).get("name") if isinstance(e.get("target"), dict) else None
            _tf = None
            if _tn0 == m.name and d < 8 and now - last_move > TANK_FACE_GAP and _is_tank(m, party):
                try:
                    _tf = tank_face_spot(m, party, e)
                except Exception:   # noqa: BLE001
                    _tf = None
            if _tf:
                m.a.call("move_to", x=_tf[0], y=_tf[1], z=_SW.water_z(m, _tf[2]))
                last_move = now
                log_every_t(m, "tank_face", 30, f"[站位] 拉 {e['name']} 转身：站到远程队友对面，让怪背对远程")
            elif (_RC.param(m, "BEHIND_TARGET", m.cls == "rogue")) and d < 8 and now - last_move > 2.5:
                if not (m.cls == "rogue" and d <= 4.5 and _behind_of(m, e)):   # 已在背后近身就不动，不来回挪
                    bx, by, bz = behind_point(e)              # 盗贼绕到背后
                    m.a.call("move_to", x=bx, y=by, z=_SW.water_z(m, bz))
                    last_move = now
            elif d > 4.5 and m.cls == "rogue" and _tn0 and _tn0 != m.name:
                # 用户 2026-12-01「盗贼在能背后攻击的情况下，绝不绕到怪的前方」：怪在打别人时直接走向背后点，不从正面贴上去
                bx, by, bz = behind_point(e)
                m.a.call("move_to", x=bx, y=by, z=_SW.water_z(m, bz))
            elif d > 4.5:
                m.a.call("move_to", x=e["pos"][0], y=e["pos"][1], z=_SW.water_z(m, e["pos"][2]))
            # 用户 2026-11-24「战士为啥很少冲锋」：近一天 489 场只冲锋 18 次。原来只在第一轮（opened 之前）、
            # 正好 8–25 码时试一次；切战斗姿态会触发公共冷却，紧接着的 Charge 被预检挡掉（「Charge（公共冷却）」），
            # 切了 136 次姿态只冲出 18 次。现在：脱战、8–25 码、冲锋没冷却时每轮都试（不限第一轮），
            # 切完姿态等公共冷却（1.1 秒）再冲；进战后（冲不了）就不再试
            if m.cls == "warrior" and not getattr(m, "_charged", None) == eid and 8 <= d <= 25 \
                    and not st.get("combat") and m.spell("Charge") \
                    and not (e.get("target") or (e.get("hp") or {}).get("pct", 100) < 100) \
                    and m.__dict__.get("_cd", {}).get("Charge", 0) <= time.time():
                try:
                    if m.spell("Battle Stance") and "Battle Stance" not in C._aura_names(m.st) and m.cast("Battle Stance"):
                        log(m.a, "[P234] 战士冲锋前切回战斗姿态（Charge 只能在战斗姿态放），等公共冷却再冲")
                        time.sleep(1.1)
                except Exception:   # noqa: BLE001
                    pass
                if try_cast(m, ["Charge"], eid):
                    m._charged = eid
            if not opened:
                # 第 201 轮 P410：协助已开战目标时自己已在战斗，Charge 必报 SPELL_FAILED_AFFECTING_COMBAT（60 分钟 3 次），先判断
                # 第 203 轮 P410 重开：23 分钟仍 2 次 code 0，都是协助队友已开战的目标；st["combat"] 可能还没刷成 True，
                # 所以再看目标：已有仇恨对象或血量 <100% 就是队友打着的，不发 Charge；发过一次不论成败都记下，不重试
                _engaged = bool(e.get("target")) or (e.get("hp") or {}).get("pct", 100) < 100
                if m.cls == "warrior" and 8 <= d <= 25 and getattr(m, "_charged", None) != eid and not st.get("combat") \
                        and not _engaged:
                    try_cast(m, ["Charge"], eid)
                    m._charged = eid
                m.a.call("attack", target=eid)
                m._last_attack = (eid, time.time())
                opened = True
            maybe_interrupt(m, e)
            m._tgt_dist = d                           # 给选技能用：射程外的技能先不放
            m._tgt_ent = e                            # 给选技能用：背后判断（背刺）、目标血量（收尾 / 流血）
            m._use_skill(eid, st)
        else:
            # 用户 2026-11-23：施法者在水里也浮在水面打
            _sz = _SW.surface_z(m)
            if _sz is not None and m.pos[2] < _sz - 1.5:
                m.a.call("move_to", x=m.pos[0], y=m.pos[1], z=_sz)
                log_every_t(m, "floatup", 20, f"[水中战斗] 沉到水面下 {round(_sz - m.pos[2], 1)} 码，先浮到水面再打")
                time.sleep(1.0)
                continue
            # casters: hold 18–27 yd and keep clear of other packs
            if mage_close_defense(m, party, eid, ents, st):   # 法师被近身：变羊 / 冰环后撤（用户 2026-11-20）
                last_move = time.time()
                continue
            import rolectl as _RC
            lo, hi = _RC.param(m, "RANGED_MIN", 18), _RC.param(m, "RANGED_MAX", 27)
            # 用户 2026-11-21：「全队到怪旁边近战动手了，远程反向跑到一定距离才开始放，怪还没挨几下法术就死了」。
            # 怪正在打别人（坦克 / 近战）、自己又在法术射程内时原地直接放，不再先退到 18–27 码；
            # 只有怪冲着自己来、或射程外时才走位
            _tn = (e.get("target") or {}).get("name") if isinstance(e.get("target"), dict) else None
            _on_other = bool(_tn) and _tn != m.name
            if _on_other and d <= hi + 3:
                pass
            elif d > hi + 1 or (d < 12 and not st.get("combat")):
                p = safe_caster_spot(m, e, ents, lo=lo, hi=hi)
                if p and now - last_move > 2:
                    m.a.call("move_to", x=p[0], y=p[1], z=p[2])
                    last_move = now
                if d > 30:
                    time.sleep(1.0)
                    continue
            # P14: casting while still walking to the spot cancels the cast ("Frostbolt (interrupted)").
            # After a move, wait until our position stops changing before casting.
            # move_to 是异步的：刚发出后第一次读位置常常还没变，所以要连续两次读数都不动才算站稳
            cur = m.pos
            prev, prev_pos = prev_pos, cur
            moved = prev is None or dist(prev, cur) > 0.3
            m._still = 0 if moved else getattr(m, "_still", 0) + 1
            if now - last_move < 4 and m._still < 2:
                time.sleep(0.6)
                continue
            # P108（用户 2026-11-20 15:00 要求分析死亡）：分到控制任务的法系先放控制再输出。原来 control_adds
            # 排在 _use_skill（Fireball 读条）之后，B 的 Polymorph 从分配到出手要 4–13 秒，12:33 / 12:45 两次根本没放，
            # 14:13 战士 16 秒内被两只怪打死时变羊才刚出手
            if party is not None and ((getattr(party, "plan", None) or {}).get("cc") or {}).get(m.name):
                _cc0 = dict(party.__dict__.get("cc", {}))
                control_adds(m, party, eid, ents)
                if party.__dict__.get("cc", {}) != _cc0:
                    time.sleep(1.7)                   # Polymorph 读条 1.5 秒：读完再输出，不打断它
                    continue
            maybe_interrupt(m, e)
            m._tgt_dist = d                           # 给选技能用：射程外的技能先不放
            m._tgt_ent = e                            # 给选技能用：背后判断（背刺）、目标血量（收尾 / 流血）
            # 用户 2026-11-21「进战延迟非常高」：远程第一发是 1.5–2.5 秒的读条，读完打到怪身上才算进战，
            # 队友开打后要 4–5 秒才进战。还没进战、怪已经在打队友时，先放瞬发技能开怪（牧师暗言术：痛、法师火焰冲击）
            if not st.get("combat") and _on_other and not getattr(m, "_opened_inst", {}).get(eid):
                for _op in OPENER_INSTANT.get(m.cls, ()):
                    _osp = m.spell(_op)
                    if not _osp or ((_osp.get("range") or 30) + 1) < d:
                        continue
                    if m.cast(_op, eid):
                        m.__dict__.setdefault("_opened_inst", {})[eid] = time.time()
                        try:
                            C.mark_cast(m, _op, _osp, 0, eid, time.time())
                        except Exception:   # noqa: BLE001
                            pass
                        log(m.a, f"[进战] {e['name']} 在打 {_tn}，先放瞬发 {_op} 进战")
                        break
            m._use_skill(eid, st)
            _sw = m.__dict__.pop("_switch_to", None)
            if _sw and _sw != eid and any(x["id"] == _sw and x.get("alive", True) for x in ents):
                eid = _sw                                 # 当前目标活不过读条：换去打另一只在打队友的怪
                continue
            opened = True
        if m.cls in ("warrior", "paladin"):
            n_att = len([a for a in st.get("attacker_details") or [] if (a.get("distance") or 99) < 10])
            if n_att >= 3 or e.get("elite"):
                import brain as _b
                _b.wear_tank_set(m, True)              # 多怪 / 精英：单手 + 盾
        if party is not None:
            control_adds(m, party, eid, ents)
            nt = tank_guard(m, party, eid, ents)        # 坦克：有怪在打队友时才嘲讽 / 换目标
            if nt and nt != eid and any(x["id"] == nt for x in ents):
                eid = nt
                opened = True
                continue
            try:                                        # 用户 2026-11-21 战场观察：输出职业救有危险的治疗 / 远程
                import watch as _W
                pt = _W.peel(m, party, eid, ents)
            except Exception as ex:   # noqa: BLE001
                pt = None
                log(m.a, "[观察] peel 出错：", repr(ex)[:80])
            if pt and pt != eid:
                eid = pt
                m._cur_eid = eid
                opened = False if m.cls in MELEE else opened   # 近战换目标要重新发 attack
                continue
        import materials as _MATp
        _MATp.use_potions(m, st)                     # 危急时喝药
        import rolectl as _RCb
        if st.get("hp_pct", 100) < _RCb.param(m, "BANDAGE_HP", 40) and not st.get("attacker_details"):
            import materials as _MAT                 # nobody hitting us → bandage is safe
            if _MAT.use_bandage(m):
                continue
        if heal_party(m, party):                    # 治疗职业：先照顾血最少的队友
            continue
        if st.get("hp_pct", 100) < 40 and m.cls in C.HEALS and \
                not (m.cls == "paladin" and party is not None and healer_ok(party)):
            for h in C.HEALS[m.cls]:
                if m.cast(h):
                    break
        combat_wait(m)
    return False


def combat_wait(m):
    """用户 2026-11-21「加快战斗出手：法术不间断地放，放完一个接下一个不能停顿；近战按最大 DPS 放」。
    战斗循环原来每轮末尾固定睡 1 秒，加上 look + status 两次调用，法师寒冰箭读完到下一发中位数空 1.2 秒，
    战士 / 盗贼两次出手之间 2.1 秒（GCD 只有 1.5 / 1.0 秒）。现在只等到公共冷却 / 读条结束，没东西要等就短睡一下。"""
    now = time.time()
    left = max(m.__dict__.get("_gcd_until", 0), m.__dict__.get("_cast_busy", 0)) - now
    if left > 0.03:
        time.sleep(min(left + 0.02, 1.0))
    else:
        time.sleep(0.05 if m.cls not in MELEE else 0.12)


# ---------------- pulling ----------------
HEALERS = {"priest"}


def healer_ok(party):
    """A living healer with mana in the party (then the paladin tanks & deals damage instead)."""
    return any(x.cls in HEALERS and x.st.get("life", {}).get("state") == "alive"
               and (x.st.get("power") or {}).get("pct", 100) > 15 for x in party.members)


def choose_puller(party):
    """Playbook decides (default: a ranged DPS; healers never; no ranged DPS → the tank pulls)."""
    try:
        import rolectl as RC
        return RC.book(party).puller(party.members, RC.ensure_roles(party))
    except Exception:   # noqa: BLE001
        pass
    ranged = [x for x in party.members if x.cls in RANGED and x.cls not in HEALERS
              and x.st.get("life", {}).get("state") == "alive"]
    return min(ranged, key=lambda x: x.st.get("hp_pct", 100) * -1) if ranged else None


def pull(m, party, e):
    """Ranged pulls from max range; returns once the mob is on its way (or 12 s)."""
    if e.get("aggressive") is False and e.get("reaction") != "hostile":
        return                                              # neutral: just open normally
    puller = choose_puller(party)
    if not puller or puller is m and m.cls in MELEE:
        return
    party.pulling = e["id"]
    party.pulling_t = time.time()
    log(m.a, f"{puller.name} 远程拉怪 {e['name']}（孤立度 {e.get('_iso', '?')}）")
    t0 = time.time()
    try:
        while time.time() - t0 < 12:
            x = next((o for o in m.look(limit=40) if o["id"] == e["id"]), None)
            if not x or not x.get("alive", True):
                break
            if (x.get("hp") or {}).get("pct", 100) < 100 or dist(x["pos"], m.pos) < 10:
                break                                       # pulled — it's coming to us
            time.sleep(0.8)
    finally:
        party.pulling = None        # a network error here used to leave melee waiting forever


def puller_tick(m, party):
    """Follower side: if we're the designated puller, shoot the mob from range."""
    eid = getattr(party, "pulling", None)
    if not eid or choose_puller(party) is not m:
        return False
    ents = m.look(limit=40)
    e = next((x for x in ents if x["id"] == eid), None)
    if not e:
        return False
    if e["distance"] > PULL_RANGE:
        p = safe_caster_spot(m, e, ents, lo=22, hi=PULL_RANGE)
        if p:
            m.a.call("move_to", x=p[0], y=p[1], z=p[2])
            time.sleep(1.5)
        return True
    try_cast(m, PULL_SPELLS.get(m.cls, []), eid)
    time.sleep(1.5)
    return True


# 呼吸 / 溺水 / 上岸搬到 domains/survival/water.py（阶段 2）；外部访问经末尾 __getattr__ 转发

WARRIOR_HEAL_BONUS = 25   # 选治疗目标时战士 / 坦克的血量按低这么多算（优先保战士）
HEAL_CRIT = 35            # 别人预测血量低于这个就先救他，不让给战士

HEAL_RULES = {
    # 用户 2026-11-23「最近我好像没看到牧师给战士回血」：原来 Lesser Heal(<60) 排在 Heal(<50) 前面，血量 <50 的人
    # 一定也 <60，永远先选 Lesser Heal（小治疗），大治疗 Heal 一次都没放过（14:39 战士 40→26→3% 只吃到 Lesser Heal）。
    # 顺序改成：盾 → 血少（<50）先上 Heal → 一般受伤用 Lesser Heal → Renew
    # 用户 2026-11-28「牧师要保证所有队员都在 70% 以上的生命」：Lesser Heal 60 → 70，Renew 70 → 80（掉到 80 先挂 Renew，
    # 70 以下读 Lesser Heal，50 以下读 Heal）
    "priest": [("Power Word: Shield", 75, "tank"), ("Heal", 50, "any"), ("Lesser Heal", 70, "any"),
               ("Renew", 80, "any")],
    "paladin": [("Holy Light", 40, "any")],
}

# 用户 2026-11-21「牧师的治疗要有提前量」：治疗从决定到生效要时间（读条 + 网络约 0.6 秒，Renew 第一跳 3 秒），
# 按现在的血量判断等于晚了一拍。11-21 牧师的快照里，掉血时中位每秒 1.8%、P90 每秒 4.1%，
# Heal 读条 3.2 秒期间最多能再掉 13%。所以按「最近 5 秒的掉血速度 × 生效所需时间」预测生效时的血量，用它比阈值。
HEAL_LEAD = {"Power Word: Shield": 0.6, "Lesser Heal": 2.4, "Heal": 3.8, "Greater Heal": 3.6,
             "Flash Heal": 2.1, "Renew": 3.0, "Holy Light": 3.1}
HP_WIN = 5.0             # 用最近这么多秒的血量算掉血速度
HIT_RATE_GUESS = 2.0     # 正在挨打、但还没有足够样本时，按每只攻击者每秒掉这么多 % 估


def _note_hp(party, x, hp):
    h = party.__dict__.setdefault("_hp_hist", {}).setdefault(x.name, [])
    now = time.time()
    if h and now - h[-1][0] < 0.3:
        return
    h.append((now, hp))
    while h and now - h[0][0] > HP_WIN * 2:
        h.pop(0)


def _drop_rate(party, x):
    """最近 HP_WIN 秒每秒掉多少 %（只算掉血，回血不算负数）。样本不够时按攻击者数估。"""
    h = (party.__dict__.get("_hp_hist") or {}).get(x.name) or []
    now = time.time()
    win = [s for s in h if now - s[0] <= HP_WIN]
    rate = 0.0
    if len(win) >= 2 and win[-1][0] - win[0][0] >= 1.0:
        peak = max(win, key=lambda s: s[1])
        if peak[0] < win[-1][0]:
            rate = max(0.0, (peak[1] - win[-1][1]) / (win[-1][0] - peak[0]))
    n_att = len([a for a in x.st.get("attacker_details") or [] if (a.get("distance") or 99) <= 10])
    if n_att and rate == 0.0 and len(win) < 3:
        rate = HIT_RATE_GUESS * n_att
    return rate


def _pred_hp(party, x, hp, spell):
    return hp - _drop_rate(party, x) * HEAL_LEAD.get(spell, 1.0)


def heal_party(m, party):
    """Heal the lowest teammate under the threshold. Returns True if a heal was cast."""
    if party is None or m.cls not in HEAL_RULES:
        return False
    import rolectl as RC
    roles = RC.ensure_roles(party)
    b = RC.book(party)
    if roles.get(m.name) == "healer":
        emergency_only = False
    else:
        bk = b.backup_healer(party.members, roles) if b else None
        emergency_only = not (b and b.healer_down(party.members, roles) and bk is m)
    pw = m.st.get("power", {})
    if pw.get("type") == "mana" and pw.get("pct", 100) < 10:
        return False
    try:
        info = m.a.call("party")
    except Exception as ex:   # noqa: BLE001 — P348：接口 502 / 504 时 party 调用抛 HTTPError，这一轮不治疗，别让整个 tick 抛出去
        _t = getattr(heal_party, "_p348_t", 0)
        if time.time() - _t > 60:
            heal_party._p348_t = time.time()
            log(m.a, f"[P348] heal_party 读 party 失败（{repr(ex)[:60]}），这一轮不治疗")
        return False
    mem = {x.get("name"): x for x in (info.get("members") or [])} if isinstance(info, dict) else {}
    tank = next((n for n, r in roles.items() if r == "tank"), party.leader.name)
    custom = RC.param(m, "HEAL_THRESHOLDS", {}) or {}
    # P166：自己 hp<40% 且被 ≥2 只怪攻击时先自保（07:12:52 牧师治疗队长 55%，3 秒后自己 47→34→10→0 死亡；
    # 原来 Power Word: Shield 只给坦克，自己血最低也轮不到）。自保时只治疗自己，盾也允许给自己
    _self_hp = m.st.get("hp_pct", 100)
    try:
        _n_att = len([a for a in (m.st.get("attacker_details") or []) if isinstance(a, dict)])
    except Exception:   # noqa: BLE001
        _n_att = 0
    self_first = _self_hp is not None and 0 < _self_hp < 40 and _n_att >= 2
    # P661：01:50 牧师 87→56→41→33→0，被 4 只围时 hp 41% 还在给队友 Renew / Shield / Heal（P166 要 <40 才自保，太晚）。
    # 被 ≥2 只怪打（补充证据 4 次围死都 ≥2 只）且 hp ≤50% 也先自保
    if not self_first and _self_hp is not None and 0 < _self_hp <= 50 and _n_att >= 2:
        self_first = True
        log_every_t(m, "p661", 15, f"[P661] 自己 hp {_self_hp}% 被 {_n_att} 只怪打，先自保")
    # P937：11:15:55 牧师 52% 被 4 只（含低级精英）围，P661 的 ≤50 差 2 个百分点，读 3.8 秒 Heal 后 3 秒死亡。
    # 不看怪等级 / 精英，只看 10 码内人数：≥3 只 hp≤70、≥2 只 hp≤60 就自保（条件随人数 / 血量变化自动解除，无封印）
    _n_near = 0
    try:
        _n_near = len([a for a in (m.st.get("attacker_details") or []) if isinstance(a, dict) and (a.get("distance") or 99) <= 10])
        if not self_first and _self_hp is not None and 0 < _self_hp and (
                (_n_near >= 3 and _self_hp <= 70) or (_n_near >= 2 and _self_hp <= 60)):
            self_first = True
            log_every_t(m, "p937", 15, f"[P937] 自己 hp {_self_hp}% 被 {_n_near} 只怪贴身围攻，先自保")
    except Exception as ex:   # noqa: BLE001
        log_every_t(m, "p937e", 300, f"[P937] 自保判定出错：{repr(ex)[:80]}")
    # P937：≥3 只贴身围攻、hp≤70 的牧师先放瞬发自保（盾 + Healing Potion，同 P354），再读治疗；放成了这一轮就结束
    if self_first and m.cls == "priest" and _n_near >= 3 and _self_hp is not None and 0 < _self_hp <= 70:
        try:
            if time.time() - getattr(m, "_p937_t", 0) > 3:
                m._p937_t = time.time()
                import brain as _B937
                if _B937._p354_selfheal(m, _self_hp):
                    log(m.a, f"[P937] 自己 {_self_hp}%，{_n_near} 只怪贴身，先放盾 / 药水，下一轮再读治疗")
                    return True
        except Exception as ex:   # noqa: BLE001
            log_every_t(m, "p937e", 300, f"[P937] 瞬发自保出错：{repr(ex)[:80]}")
    if self_first:
        log_every_p166 = getattr(m, "_p166_t", 0)
        if time.time() - log_every_p166 > 20:
            m._p166_t = time.time()
            log(m.a, f"[P166] 自保：自己 {_self_hp}%，{_n_att} 只怪攻击，先治疗自己")
    # P627：20:05 圣骑士 35%、2 只怪围，P166 只读 Holy Light（3.1 秒），不放 Divine Protection / Lay on Hands，3 次后死亡。
    # 自保且 hp<40%、≥2 只怪 10 码内贴身时先放无敌（与 P576 共用 brain.ESCAPE_SPELLS 的 paladin self），无敌也没有就 hp<25% 用 Lay on Hands
    if self_first and m.cls == "paladin" and _self_hp < 40:
        try:
            _close = [a for a in (m.st.get("attacker_details") or []) if isinstance(a, dict) and (a.get("distance") or 99) <= 10]
            if len(_close) >= 2 and time.time() - getattr(m, "_p627_t", 0) > 3:
                import brain as _B627
                _names = list((_B627.ESCAPE_SPELLS.get("paladin") or {}).get("self", []))
                _used = try_cast(m, _names) or (try_cast(m, ["Lay on Hands"]) if _self_hp < 25 else None)
                m._p627_t = time.time()
                if _used:
                    log(m.a, f"[P627] 自保：自己 {_self_hp}%，{len(_close)} 只怪贴身，先放 {_used} 再读治疗")
                else:
                    log_every_t(m, "p627n", 20, f"[P627] 自保：自己 {_self_hp}%，{len(_close)} 只怪贴身，Divine Protection / Lay on Hands 都不可用，直接读治疗")
        except Exception as ex:   # noqa: BLE001
            log_every_t(m, "p627e", 300, f"[P627] 自保脱离技能出错：{repr(ex)[:80]}")
    for spell, thr, who in HEAL_RULES[m.cls]:
        thr = custom.get(spell, thr)
        if spell == "Power Word: Shield":
            thr = RC.param(m, "SHIELD_TANK_BELOW", thr)
        if not m.spell(spell):
            continue
        if self_first and spell == "Renew":
            continue                          # P172：08:39:31 自保时选了 Renew（持续回复），2 秒后死亡；围攻中只用即时 / 大治疗
        cands = []
        for x in party.members:
            if x.st.get("life", {}).get("state") != "alive":
                continue
            if self_first and x is not m:
                continue
            hp = x.st.get("hp_pct", 100) if x is m else (mem.get(x.name) or {}).get("hp_pct", 100)
            if hp is None or hp <= 0 or (mem.get(x.name) or {}).get("dead"):
                continue                      # 第 9 轮：跳过 hp=0 / 已死的队友（x.st 可能还没刷新）
            _note_hp(party, x, hp)
            # P352：16:13 牧师被 3 只怪围攻，预计读条结束后血量已是负数（-2% / -9%）仍连读 3.8 秒的 Heal。
            # 自保时预计生效时血量 ≤0 的长读条（≥3 秒）治疗不发，改选下一个更短的法术（Lesser Heal 2.4 秒）或让药水/脱离接手
            if self_first and x is m and HEAL_LEAD.get(spell, 1.0) >= 3.0 and _pred_hp(party, x, hp, spell) <= 0:
                if time.time() - getattr(m, "_p352_t", 0) > 20:
                    m._p352_t = time.time()
                    log(m.a, f"[P352] 自保：{spell} 预计 {HEAL_LEAD.get(spell, 1.0):.1f} 秒后 {round(_pred_hp(party, x, hp, spell))}%，不读，改用更短的法术")
                continue
            # P937：围攻中预计生效时 <25% 的 ≥3 秒治疗也不读（原只拦 ≤0）；前提是还有更短的 Lesser Heal 可读，否则照读（降级不阻止）
            if (self_first and x is m and _n_near >= 2 and HEAL_LEAD.get(spell, 1.0) >= 3.0
                    and _pred_hp(party, x, hp, spell) < 25 and spell != "Lesser Heal" and m.spell("Lesser Heal")):
                log_every_t(m, "p937s", 10, f"[P937] 自保：{spell} 预计 {HEAL_LEAD.get(spell, 1.0):.1f} 秒后 {round(_pred_hp(party, x, hp, spell))}%（<25），不读，改 Lesser Heal")
                try:
                    if _pred_hp(party, x, hp, "Lesser Heal") <= 35 and time.time() - getattr(m, "_p937_esc_t", 0) > 5:
                        m._p937_esc_t = time.time()
                        import brain as _B937e
                        _B937e._p576_escape(m, [a for a in (m.st.get("attacker_details") or []) if isinstance(a, dict)], hold_ok=False, party=party)   # 尖啸等脱离技能
                except Exception as ex:   # noqa: BLE001
                    log_every_t(m, "p937e", 300, f"[P937] 脱离技能出错：{repr(ex)[:80]}")
                continue
            if _pred_hp(party, x, hp, spell) >= (15 if emergency_only else thr):
                continue                      # 用预测的生效时血量比阈值：掉得快的人提前治
            if who == "tank" and x.name != tank and not (self_first and x is m):
                continue
            if spell == "Power Word: Shield":
                auras = {a.get("name") for a in (mem.get(x.name) or {}).get("auras", []) if isinstance(a, dict)}
                if x is m:
                    auras = {a.get("name") for a in m.st.get("auras", []) if isinstance(a, dict)}
                if "Weakened Soul" in auras or "Power Word: Shield" in auras:
                    continue
            if spell == "Renew":              # 第 24 轮：72% 血量 11 秒内连发 8 次 Renew → 身上有就跳过
                auras = {a.get("name") for a in ((m.st if x is m else mem.get(x.name) or {}).get("auras") or [])
                         if isinstance(a, dict)}
                if "Renew" in auras or time.time() - getattr(m, "_renew_t", {}).get(x.name, 0) < 12:
                    continue
            cands.append((hp, x))
        if not cands:
            continue
        # 用户 2026-11-21「牧师的治疗要有提前量」：按预测的「这个治疗生效时的血量」排，而不是现在的血量
        cands = [(_pred_hp(party, c[1], c[0], spell), c[0], c[1]) for c in cands]
        # 用户 2026-11-28「牧师要保证所有队员都在 70% 以上的生命，优先保障战士的」：战士（坦克）比别人多 WARRIOR_HEAL_BONUS
        # 的优先；别人掉到 HEAL_CRIT 以下（快死）时仍先救他
        _crit = [c for c in cands if c[0] < HEAL_CRIT and not (c[2].cls == "warrior" or c[2].name == tank)]
        if _crit:
            php, hp, x = min(_crit, key=lambda c: c[0])
        else:
            php, hp, x = min(cands, key=lambda c: c[0] - (WARRIOR_HEAL_BONUS if (c[2].cls == "warrior" or c[2].name == tank) else 0))
        tid = None if x is m else (mem.get(x.name) or {}).get("id")
        if x is not m and not tid:
            continue
        m._last_heal_target = x.name         # P389：brain 记治疗统计时按这个名字找目标（party 里的 id 和 st 的 guid 对不上）
        if m.cast(spell, tid):
            _lead = f"，预计 {HEAL_LEAD.get(spell, 1.0):.1f} 秒后 {round(php)}%" if php < hp - 2 else ""
            log(m.a, f"治疗 {x.name}（{hp}%{_lead}）：{spell}")
            if spell == "Renew":
                if not hasattr(m, "_renew_t"):
                    m._renew_t = {}
                m._renew_t[x.name] = time.time()
            if spell in C.CAST_TIME:
                time.sleep(C.CAST_TIME[spell])
            return True
    return False


RES_SPELLS = ("Resurrection", "Redemption")   # P89 第 3 条：牧师 / 圣骑脱战后复活倒地的队友


_math = math                                   # res_party 用


def _real_combat(x):
    """P93 第 3 条：战斗标记且 40 码内有真正的攻击者才算在战斗（牧师「战斗标记残留（无攻击者）」不算）。"""
    return bool(x.st.get("combat")) and any((a.get("distance") or 99) <= 40 and not is_bad(a.get("id"))
                                            for a in x.st.get("attacker_details") or [])


def can_res(x):
    """x 活着、没在（真正的）战斗、会复活术：返回法术名，否则 None。"""
    if (x.st.get("life") or {}).get("state") != "alive" or _real_combat(x):
        return None
    return next((s for s in RES_SPELLS if x.spell(s)), None)


def _no_res(m, x, why):
    """P93 第 1 条：每个不复活的原因都写日志（30 秒一次）。"""
    import brain as _B
    _B.log_every(m.a, f"nores:{x.name}:{why[:12]}", 30, f"不复活 {x.name}：{why}")
    return False


RES_CLEAR_LV = 2         # P93 第 2 条：尸体旁的敌对怪不高于队伍等级 + 这么多、且不是精英，就先清掉再复活


STRANDED_GHOST_MIN = 15      # P219：灵魂状态超过这么多分钟，队里有人会复活术就去尸体处复活他


def _stranded_ghost(x):
    """P219：x 是灵魂状态、已经跑了 15 分钟还没复活（06:01–08:15 法师灵魂卡在 (-9169,569) 山脊，寻路 424 次走不出来），
    且服务器给了尸体坐标。牧师 / 圣骑去他的尸体放复活术，不再等他自己走到灵魂医者。"""
    life = x.st.get("life") or {}
    gs = getattr(x, "_ghost_since", None)
    return life.get("state") == "ghost" and bool(life.get("corpse")) and bool(gs) \
        and (time.time() - gs) / 60 >= STRANDED_GHOST_MIN


def _cpos(x):
    c = (x.st.get("life") or {}).get("corpse") if _stranded_ghost(x) else None
    return (c["x"], c["y"], c.get("z", 0)) if c else tuple(x.pos)


def res_party(m, party):
    """P89 第 3 条：队友倒地（还没释放灵魂）、自己脱战、尸体 30 码内没有敌对怪 → 走过去放复活术。
    P93：每个放弃分支写原因；尸体旁只有上限内的普通怪时记 party._res_clear，让队长先集火它们。
    返回 True 表示这一 tick 用掉了。"""
    if party is None:
        return False
    dead = [x for x in party.members if x is not m and ((x.st.get("life") or {}).get("state") == "dead"
                                                       or _stranded_ghost(x))]
    if not dead:
        return False
    x = min(dead, key=lambda y: _math.dist(m.pos[:2], _cpos(y)[:2]))
    sp = can_res(m)
    if not sp:
        if (m.st.get("life") or {}).get("state") == "alive" and any(m.spell(s) for s in RES_SPELLS):
            return _no_res(m, x, "自己在战斗中")
        return False
    pw = m.st.get("power", {})
    if pw.get("type") == "mana" and pw.get("pct", 100) < 20:
        return _no_res(m, x, f"蓝只有 {pw.get('pct')}%")
    xp = _cpos(x)
    d = _math.dist(m.pos[:2], xp[:2])
    if d > (800 if _stranded_ghost(x) else 80):
        return _no_res(m, x, f"尸体在 {round(d)} 码外")
    try:
        ents = m.look(limit=40)
    except Exception as ex:   # noqa: BLE001
        return _no_res(m, x, f"look 失败 {repr(ex)[:40]}")
    foes = [e for e in ents if e.get("kind") == "creature" and e.get("alive", True)
            and e.get("reaction") == "hostile" and e.get("pos") and _math.dist(e["pos"][:2], xp[:2]) < 30]
    if foes:
        import brain as _B
        glv = _B.party_level(party)
        easy = all(not f.get("elite") and (f.get("level") or 99) <= glv + RES_CLEAR_LV for f in foes)
        if easy:
            f = min(foes, key=lambda e: e.get("distance") or 99)
            party._res_clear = (f["id"], time.time(), x.name)
            return _no_res(m, x, f"尸体旁有 {len(foes)} 只敌对怪（{'/'.join(sorted({e['name'] for e in foes}))}），"
                                 f"等队长先清掉")
        return _no_res(m, x, f"尸体旁有 {len(foes)} 只敌对怪，有精英或高于上限，不清")
    info = m.a.call("party")
    tid = next((y.get("id") for y in (info.get("members") or []) if y.get("name") == x.name), None) \
        if isinstance(info, dict) else None
    if not tid:
        return _no_res(m, x, "party 接口里取不到他的 id")
    if _math.dist(m.pos[:2], xp[:2]) > 25:
        import brain as _B
        _B.goto(m.a, xp[0], xp[1], xp[2], tol=20, timeout=40)
        if _stranded_ghost(x) and _math.dist(m.pos[:2], xp[:2]) > 30:
            return True                      # P219：走过去要好几个 tick，下个 tick 接着走
    if m.cast(sp, tid):
        log(m.a, f"复活 {x.name}：{sp}" + ("（P219：他的灵魂卡在走不出的地方，在尸体处复活）" if _stranded_ghost(x) else ""))
        time.sleep(C.CAST_TIME.get(sp, 10.0))
        x._res_offered = time.time()
        party._res_clear = None
        return True
    return _no_res(m, x, f"{sp} 施放失败")


# ---------------- weapon skill training on easy mobs ----------------
WEAPON_SKILL = {0: "Axes", 1: "Two-Handed Axes", 4: "Maces", 5: "Two-Handed Maces", 6: "Polearms",
                7: "Swords", 8: "Two-Handed Swords", 10: "Staves", 13: "Fist Weapons", 15: "Daggers"}
TRAIN_CLASSES = {"warrior", "paladin", "rogue"}


def _weapon_skills(m):
    if time.time() - getattr(m, "_wskill_t", 0) > 300:
        r = m.a.call("skills")
        m._wskill = {s["name"]: (s.get("value", 0), s.get("max", 0))
                     for s in (r.get("skills") or []) if isinstance(r, dict) and s.get("category") == 6}
        m._wskill_t = time.time()
    return getattr(m, "_wskill", {})


def train_weapon_start(m, e, st):
    """Easy fight → swap to the owned weapon with the lowest (unfinished) skill. Returns swap info."""
    import items as I
    # P31 第 3 条：只在单只、比自己低 2 级以上、自己血量 >70% 时换练习武器
    if m.cls not in TRAIN_CLASSES or e.get("elite") or (e.get("level") or 99) > m.level - 2 \
            or st.get("hp_pct", 100) <= 70:
        return None
    if len([a for a in st.get("attacker_details") or [] if (a.get("distance") or 99) < 10]) >= 2:
        return None
    # P412：09:05、09:15、09:26 Linyeshtwo 落单赶路被攻击后停下来练 Maces，换武器后血量掉到 52–59%，换回主武器时已来不及，
    # 09:26:21 死亡。练武器只在队长 50 码内时做；离队长 >50 码（落单 / 追队 / 赶路被拦）不换
    try:
        _pt = getattr(m, "_party", None)
        _ld = getattr(_pt, "leader", None)
        _lp = (_ld.st or {}).get("pos") if _ld is not None and _ld is not m else None
        _mp = (m.st or {}).get("pos")
        if _lp and _mp and math.hypot(_lp["x"] - _mp["x"], _lp["y"] - _mp["y"]) > 50:
            log_every_t(m, "p412", 60, "[P412] 离队长超过 50 码，不换练习武器")   # P439：原来每次都写，累计 1033 行
            return None
    except Exception:   # noqa: BLE001
        pass
    # P837：圣骑士队长每场简单怪换一次武器（10 分钟 30 多次），换武器触发公共冷却挡住圣印 / 审判，团灭战斗里还在换。
    # 这里先拦：队友有人在战斗 / ≥3 只敌对在打 / 距上次换武器不足 180 秒；已在练习武器上（_train_hold）就保持不再换
    try:
        _now = time.time()
        _pt2 = getattr(m, "_party", None)
        _mate_fight = any(x is not m and (x.st or {}).get("combat") for x in (getattr(_pt2, "members", None) or []))
        _n_att = len(st.get("attacker_details") or [])
        _why = ("队友在战斗中" if _mate_fight else "≥3 只敌对在打" if _n_att >= 3
                else "距上次换武器不足 180 秒" if _now - getattr(m, "_train_t0", 0) < 180 else "")
        if getattr(m, "_train_hold", None):
            if _why and not _why.startswith("距上次"):
                log_every_t(m, "p837h", 60, f"[P837] {_why}，把练习武器换回主武器")
                train_weapon_end(m, None, force=True)
            return None                                  # 还在练习武器上（保持 ≥120 秒），不再换
        if _why:
            log_every_t(m, "p837", 60, f"[P837] {_why}，不换练习武器")
            return None
    except Exception as _ex:   # noqa: BLE001
        log_every_t(m, "p837e", 60, f"[P837] 检查出错：{_ex!r}")
    skills = _weapon_skills(m)
    # 用户 2026-11-28「盗贼的主手武器怎么是灰色的」：盗贼副手本来就是匕首（Hollowfang Blade），Daggers 平时就在涨，
    # 却为练 Daggers（114/115）把主手的绿剑换成灰色 Fisherman Knife。身上已经装着的武器类型不再专门换练习武器
    _eq0 = m.a.call("equipment").get("slots") or {}
    _worn = set()
    for _k, _v in _eq0.items():
        if _k in ("main_hand", "off_hand") and _v and _v.get("id"):
            _wi = I.info(m.a, _v["id"]) or {}
            _worn.add(WEAPON_SKILL.get(_wi.get("subclass_id")))
    best = None
    for it in m.bag_items().get("items", []):
        inf = I.info(m.a, it["id"]) or {}
        if inf.get("class") != "weapon":
            continue
        name = WEAPON_SKILL.get(inf.get("subclass_id"))
        if name in _worn:
            continue
        val, mx = skills.get(name, (None, None))
        if val is None or val >= mx or (inf.get("required_level") or 0) > m.level:
            continue                       # not learned / already maxed / too high level
        if mx - val <= 3:
            continue                       # P837：只差 ≤3 点（如 123/125）不专门换，日常战斗里自然会涨
        if best is None or val < best[0]:
            best = (val, it, name, mx)
    if not best:
        return None
    eq = m.a.call("equipment").get("slots") or {}
    prev = [v["id"] for k, v in eq.items() if k in ("main_hand", "off_hand") and v]
    r = m.a.call("equip", item=best[1]["id"])
    if isinstance(r, dict) and r.get("error"):
        return None
    log(m.a, f"打简单的怪顺便练 {best[2]}（{best[0]}/{best[3]}），换上 {best[1]['name']}")
    m._wskill_t = 0
    m._train_t0 = time.time()                # P837：换上的时刻，用于「保持 ≥120 秒」和「两次换武器间隔 ≥180 秒」
    return prev


def train_weapon_end(m, prev, force=False):
    """Put the usual weapon(s) back after the training fight.
    P837：换上练习武器后保持 ≥120 秒，不在每场战斗后换回；force=True（情况变坏 / 不适合练）立刻换回。"""
    hold = getattr(m, "_train_hold", None)
    if prev and hold and prev != hold:
        prev = hold
    prev = prev or hold
    if not prev:
        return
    if not force and time.time() - getattr(m, "_train_t0", 0) < 120:
        m._train_hold = prev
        log_every_t(m, "p837k", 60, "[P837] 练习武器还没换满 120 秒，这场打完不换回")
        return
    m._train_hold = None
    for iid in prev:
        m.a.call("equip", item=iid)


# ---------------- 阶段 2：搬走的名字转发到领域模块 ----------------
# 外部代码照旧写 T.breath_guard / T.in_wet_nogo / T.WET_OK[...] = ...，这里按名字转发到当前（热更新后）的模块。
_MOVED_ZN = {'WET_Z', 'wet_ok_min_z', 'wet_surface_z', '_wet_box', 'in_wet_water', 'in_wet_nogo', 'LAKE_SURFACE_Z', '_wet_ok', 'WET_OK_MIN_Z', 'WET_OK', 'mob_in_water', 'p510_wet_pt', 'wet_land_z', 'LAKE_LAND_Z', 'WET_NOGO'}
_MOVED_SW = {'DIVE_MAX_S', 'p809_shore_first', 'P929_MARGIN_S', '_shore_pick', 'breath_guard', 'surface_z', 'P924_LOCK_S', 'breath_left', 'P924_NONE_S', 'SURF_SHORE_LOCK_S', 'dive_open', 'BREATH_TRUST', '_surface', '_surf_shore', 'open_object', 'water_z', 'p929_over_budget', 'DIVE_RESERVE_S', 'SURF_SHORE_S', '_breath_pct', 'DIVE_REACH', 'p510_ashore', 'P809_HP', 'P809_MAX_S', 'P929_SWIM_YPS', 'P929_BREATH_S'}


def __getattr__(name):
    if name in _MOVED_ZN:
        return getattr(_ZN, name)
    if name in _MOVED_SW:
        return getattr(_SW, name)
    raise AttributeError(f"module 'tactics' has no attribute {name!r}")
