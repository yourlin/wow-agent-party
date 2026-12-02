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
# P394：Redridge 的 Lake Everstill 水面（map, x_min, x_max, y_min, y_max）。11-24 02:37 三人在这里水中被 Murloc 杀死，
# 服务器不给呼吸值时水面游泳 90 秒才超时。落在框里：游泳超时放宽改 40 秒、怪在框里不主动拉、炉石改绑的路线穿过框就不去
# P502：11-25 03:41–05:45 在框外 11 人次死亡（x -9580~-9276、y -2830~-2380，含 Tidecaller 营 (-9600,-2600) 和南段 (-9345,-2827)），框扩成 x -9650~-9200、y -2900~-2000
WET_NOGO = [(0, -9650.0, -9200.0, -2900.0, -2000.0),
            # 用户 2026-12-02「按这三条修机器人」第 3 条：Wetlands 中部沼泽水塘（米奈希尔港东）。12-02 08:18–09:22 四人困在
            # 这片水里 40 多分钟，08:32 Linyeshthree 在 (-3128,-1437) 水中被 Fen Creeper 打死。namigator 地形：塘底 z3–5、岸 z8–13
            (0, -3160.0, -3100.0, -1480.0, -1425.0)]


# P510：回干点 / 浅滩点必须是真陆地：湖框内地形高度要高于水面（z≈57）+ 3
LAKE_LAND_Z = 60.0
LAKE_SURFACE_Z = 57.0
# 每个湖框自己的高度（WET_NOGO 序号 -> (水面 z, 陆地 z, 岸边放行最低 z)）。没登记的框按 Lake Everstill：57 / LAKE_LAND_Z / WET_OK_MIN_Z。
# 原来这三个高度是全局常量，Everstill 以外的水域（水面 z≈7）整片都会被当成水下，所以别的水域一直没法登记成湖框
WET_Z = {1: (6.8, 8.0, 7.8)}


def _wet_box(map_id, pt):
    """pt 落在哪个湖框（WET_NOGO 序号），不在任何框里返回 None。不看 WET_OK 放行圈。"""
    for i, (mp, x0, x1, y0, y1) in enumerate(WET_NOGO):
        if mp == map_id and x0 <= pt[0] <= x1 and y0 <= pt[1] <= y1:
            return i
    return None


def wet_surface_z(map_id, pt):
    """pt 所在湖框的水面高度；不在框里按 Lake Everstill（LAKE_SURFACE_Z）。"""
    i = _wet_box(map_id, pt)
    return WET_Z[i][0] if i in WET_Z else LAKE_SURFACE_Z


def wet_land_z(map_id, pt):
    """pt 所在湖框里算「真陆地」的最低高度；不在框里 / 没登记按 LAKE_LAND_Z。"""
    i = _wet_box(map_id, pt)
    return WET_Z[i][1] if i in WET_Z else LAKE_LAND_Z


def wet_ok_min_z(map_id, pt):
    """pt 所在湖框里岸边放行圈 / 水里的怪的分界高度；不在框里 / 没登记按 WET_OK_MIN_Z。"""
    i = _wet_box(map_id, pt)
    return WET_Z[i][2] if i in WET_Z else WET_OK_MIN_Z


def p510_wet_pt(map_id, x, y, z):
    """P510：这个点在湖框内且高度低于这个框的陆地高度（水面或水下），不能当回干点 / 浅滩点。"""
    try:
        return in_wet_nogo(map_id, (x, y)) and z < wet_land_z(map_id, (x, y))
    except Exception:   # noqa: BLE001
        return False


def in_wet_water(map_id, pt):
    """P579：终点 / 刷新点是否算「在湖里」：在 WET_NOGO 框内，且高度未知或低于 LAKE_LAND_Z（水面 + 3 码）。
    湖岸、湖畔镇的点地形高于水面，不再被整块矩形框掉。pt 只有 x,y（没有 z）时退回整块矩形判断。"""
    try:
        if not in_wet_nogo(map_id, pt):
            return False
        z = pt[2] if len(pt) > 2 else None
        return z is None or z < wet_land_z(map_id, pt)
    except Exception:   # noqa: BLE001
        return False


# 用户 2026-11-27「把卖鱼的任务做完」：用户指令步骤带 zone_ok 时，brain.cur_order 在这里登记岸边放行圈
# {(map, x, y): (r, until)}。圈内的点不算湖框：带 z 的要 z ≥ WET_OK_MIN_Z（陆地 / 浅水，水面 z≈57），不带 z 的平面点放行。
# 步骤结束后不再续期，最多 3 分钟自动失效
WET_OK = globals().get("WET_OK") or {}
WET_OK_MIN_Z = 58.5     # 主会话 10:37：55 太低，10:33 法师在 z55–57 的浅水里被打死；水面 z≈57，留 1.5 码


def _wet_ok(map_id, pt):
    now = time.time()
    for (mp, x, y), (r, until) in list(WET_OK.items()):
        if until < now:
            WET_OK.pop((mp, x, y), None)
            continue
        if mp == map_id and ((pt[0] - x) ** 2 + (pt[1] - y) ** 2) ** 0.5 <= r:
            return len(pt) < 3 or pt[2] is None or pt[2] >= wet_ok_min_z(map_id, pt)
    return False


def in_wet_nogo(map_id, pt):
    try:
        hit = any(mp == map_id and x0 <= pt[0] <= x1 and y0 <= pt[1] <= y1 for mp, x0, x1, y0, y1 in WET_NOGO)
        return hit and not (WET_OK and _wet_ok(map_id, pt))
    except Exception:   # noqa: BLE001
        return False


def mob_in_water(map_id, pos):
    """P610：这只怪是否站在 Lake Everstill 水里。「选怪」「顺手打」「分头打怪」「集火 / 开战前分工」「协助放行（P557 战力）」共用。
    pos 带 z：在湖框内且 z < WET_OK_MIN_Z（水面 z≈57）就算水里，不吃 WET_OK 放行圈（圈只放行岸边的点）；没有 z 时退回 in_wet_nogo。"""
    try:
        if not pos:
            return False
        if len(pos) < 3 or pos[2] is None:
            return in_wet_nogo(map_id, pos)
        return _wet_box(map_id, pos) is not None and pos[2] < wet_ok_min_z(map_id, pos)
    except Exception:   # noqa: BLE001
        return False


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
        if tank_down_bail(m, party, st, ents):          # P99 第 2 条
            rec["bail"] = True
            return False
        if breath_guard(m, st):
            continue
        if p809_shore_first(m, st):          # P809：水里被打血 <80% 先上岸再还手
            continue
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
            _sz = surface_z(m)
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
                m.a.call("move_to", x=_tf[0], y=_tf[1], z=water_z(m, _tf[2]))
                last_move = now
                log_every_t(m, "tank_face", 30, f"[站位] 拉 {e['name']} 转身：站到远程队友对面，让怪背对远程")
            elif (_RC.param(m, "BEHIND_TARGET", m.cls == "rogue")) and d < 8 and now - last_move > 2.5:
                if not (m.cls == "rogue" and d <= 4.5 and _behind_of(m, e)):   # 已在背后近身就不动，不来回挪
                    bx, by, bz = behind_point(e)              # 盗贼绕到背后
                    m.a.call("move_to", x=bx, y=by, z=water_z(m, bz))
                    last_move = now
            elif d > 4.5 and m.cls == "rogue" and _tn0 and _tn0 != m.name:
                # 用户 2026-12-01「盗贼在能背后攻击的情况下，绝不绕到怪的前方」：怪在打别人时直接走向背后点，不从正面贴上去
                bx, by, bz = behind_point(e)
                m.a.call("move_to", x=bx, y=by, z=water_z(m, bz))
            elif d > 4.5:
                m.a.call("move_to", x=e["pos"][0], y=e["pos"][1], z=water_z(m, e["pos"][2]))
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
            _sz = surface_z(m)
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


# ---------------- drowning guard ----------------
def _breath_pct(st):
    b = st.get("breath")
    if not b:
        return None
    if isinstance(b, dict):
        if b.get("pct") is not None:
            return b["pct"]
        if b.get("max"):
            return 100 * (b.get("cur") or 0) / b["max"]
        if b.get("max_sec"):                 # 服务器实际给的是 remaining_sec / max_sec（status 说明）
            return 100 * (b.get("remaining_sec") or 0) / b["max_sec"]
    if isinstance(b, (int, float)):
        return b
    return None


def breath_left(st):
    """剩余氧气秒数；没有氧气条（在水面 / 岸上，满氧）返回 None。"""
    b = st.get("breath")
    if isinstance(b, dict) and b.get("remaining_sec") is not None:
        return b["remaining_sec"]
    return None


# ---------------- 潜水开箱（用户 2026-11-23：学会潜水开箱，开完立即上浮，注意氧气；水中战斗浮在水面） ----------------
DIVE_MAX_S = 30          # 单次潜水最长秒数（1.12 氧气 60 秒，留一半上浮）
DIVE_RESERVE_S = 22      # 剩余氧气少于这个就放弃、上浮
DIVE_REACH = 4.0


def surface_z(m):
    """水面高度：入水那一刻的 z（breath_guard 记的 _swim_z）。不在水里返回 None。"""
    st = m.st or {}
    if not st.get("swimming"):
        return None
    return getattr(m, "_swim_z", None)


def _surface(m, x, y, sz, shore):
    """立即上浮：先垂直游到水面，再回岸边。"""
    try:
        m.a.call("move_to", x=x, y=y, z=sz + 1.0)
        for _ in range(16):
            time.sleep(0.5)
            st = m.status()
            if not st.get("swimming") or breath_left(st) is None:
                break
        if shore:
            m.a.call("move_to", x=shore[0], y=shore[1], z=shore[2])
            time.sleep(2.0)
    except Exception:   # noqa: BLE001
        pass


def dive_open(m, ent):
    """潜到水下的物体（箱子、淤泥）旁 use_object，开完立刻上浮回岸。返回 use_object 的结果；没开成返回 None。
    下潜前要满氧、附近 25 码没有敌对怪；下潜中每 0.5 秒看一次氧气，剩余 < DIVE_RESERVE_S 秒或超过 DIVE_MAX_S 就放弃上浮。"""
    ox, oy, oz = ent["pos"][:3]
    st = m.status()
    me = st.get("pos") or {}
    shore = getattr(m, "_last_dry", None) or (me.get("x"), me.get("y"), me.get("z"))
    if st.get("combat") or st.get("attacker_details"):
        log(m.a, f"[潜水] 战斗中，先不潜下去开 {ent['name']}")
        return None
    bl = breath_left(st)
    if bl is not None and bl < 50:
        log(m.a, f"[潜水] 氧气只剩 {round(bl)} 秒，先上浮回满再潜")
        _surface(m, me.get("x"), me.get("y"), max(me.get("z", oz), oz) + 8, shore)
        return None
    sz = surface_z(m) or max(me.get("z", oz), shore[2] if shore and shore[2] is not None else oz)
    log(m.a, f"[潜水] 下潜开 {ent['name']}（深 {round(sz - oz)} 码），开完立即上浮")
    m.a.call("move_to", x=ox, y=oy, z=sz)                  # 先在水面游到正上方
    t0 = time.time()
    while time.time() - t0 < 20:
        time.sleep(0.5)
        p = m.status().get("pos") or {}
        if math.dist((p.get("x", 0), p.get("y", 0)), (ox, oy)) < 3:
            break
    m.a.call("move_to", x=ox, y=oy, z=oz)                   # 垂直下潜
    t1, res = time.time(), None
    while time.time() - t1 < DIVE_MAX_S:
        time.sleep(0.5)
        st = m.status()
        p = st.get("pos") or {}
        bl = breath_left(st)
        if bl is not None and bl < DIVE_RESERVE_S:
            log(m.a, f"[潜水] 氧气剩 {round(bl)} 秒，放弃 {ent['name']}，上浮")
            break
        if math.dist((p.get("x", 0), p.get("y", 0), p.get("z", 0)), (ox, oy, oz)) <= DIVE_REACH:
            res = m.a.call("use_object", target=ent["id"])
            if isinstance(res, dict) and "too far" in str(res.get("error", "")):
                m.a.call("move_to", x=ox, y=oy, z=oz)
                time.sleep(1.0)
                res = m.a.call("use_object", target=ent["id"])
            break
    st = m.status()
    log(m.a, f"[潜水] {ent['name']} → {str(res)[:100]}；氧气剩 {breath_left(st)} 秒，上浮")
    _surface(m, ox, oy, sz, shore)
    return res if isinstance(res, dict) and not res.get("error") else None


def open_object(m, ent):
    """开任务物体：在水下（比自己低 3 码以上，或自己在游泳）就潜水开，否则直接 use_object。"""
    st = m.st or {}
    me = st.get("pos") or {}
    oz = (ent.get("pos") or [0, 0, 0])[2]
    if st.get("swimming") or (me.get("z") is not None and oz < me["z"] - 3):
        return dive_open(m, ent)
    return m.a.call("use_object", target=ent["id"])


def log_every_t(m, key, every, msg):
    k = "_le_" + key
    if time.time() - m.__dict__.get(k, 0) > every:
        m.__dict__[k] = time.time()
        log(m.a, msg)


def water_z(m, z):
    """水中战斗浮在水面：在游泳时，移动目标的高度不低于水面。"""
    sz = surface_z(m)
    return z if sz is None else max(z, sz)


def _shore_pick(m, p, banned, avoid=False):
    """P376 重开：22:12–22:17 Redridge 湖边，breath_guard 的「改走点」(-9283,-2289)/(-9297,-2307)/(-9248,-2144) 是
    以前记下的干地点，地形高度 57–67，比水面高 5–12 码（陡岸 / 岸顶），游得过去爬不上去，5 个人游了 130–250 秒。
    用本地网格（namigator）的地形高度找真正的浅滩：从当前位置向外 6–72 码、16 个方向，找「地形比水面（我的 z）高
    0.3–4 码」的最近点（缓坡能走上去），跳过已经试过失败的点（banned，12 码内）。找不到返回 None。"""
    try:
        from lib import _nav
        if _nav is None or not p:
            return None
        mp = (m.st or {}).get("map", 0) or 0
        z0 = p.get("z", 0)
        # P754：Redridge 湖岸点 z62–65 比水面（≈54.5）高 8–11 码是崖，游到脚下爬不上去。水面 = 入水 z 与当前 z 的较高者，岸点高出水面 >8 码的不要
        _wz754 = max(z0, getattr(m, "_swim_z", None) or z0)
        # P433：14:14 Redridge 湖底，z0 是潜水深度（湖底），挑的「浅滩」z44–58 只比湖底高 1–4 码，仍在水下，
        # 5 人一路换点游了 12–36 码都没上岸，Linyeshfive 死在第一个「浅滩」(-9354,-2138,z44.8)。
        # 参照高度改用最近的干地点（岸上）的 z：地面要不低于岸边，才算真正能走上去
        _dry = getattr(m, "_last_dry", None)
        # P981：没呼吸值且连续游泳 ≥60 秒（卡在水里）时，参照高度用当前水面，不被入水点 z 抬高（z≈12 把脚边 6–10 的缓坡岸全排除了），
        # 并先查 6–18 码的近岸点（水面 +0.5 ~ +5）；其余情况照旧
        _near981 = False
        try:
            _t0981 = getattr(m, "_swim_tot0", None)
            _near981 = bool(_t0981) and time.time() - _t0981[0] >= 60 and _breath_pct(m.st or {}) is None and bool((m.st or {}).get("swimming"))
        except Exception:   # noqa: BLE001
            _near981 = False
        if _near981:
            z0 = p.get("z", 0)
        elif _dry and math.dist((_dry[0], _dry[1]), (p["x"], p["y"])) < 250:
            z0 = max(z0, _dry[2] - 1.0)
        _lo981 = 0.5 if _near981 else 1.0
        # P955：avoid=True 时（浅滩点已失败 ≥2 个），新目标离我 ≥30 码，且与每个失败点的方向夹角 ≥90°，沿岸换一片岸
        # P981：近岸模式下 avoid 也从 6 码起找（方向过滤仍在），脚边的岸才不会被跳过
        _fa955 = [math.atan2(b[1] - p["y"], b[0] - p["x"]) for b in banned] if avoid else []
        for r in range(6 if (_near981 or not avoid) else 30, 75, 6):
            best = None
            for k in range(16):
                a = k * math.pi / 8
                x, y = p["x"] + r * math.cos(a), p["y"] + r * math.sin(a)
                if any(math.dist((x, y), b[:2]) < 12 for b in banned):
                    continue
                if any(abs(math.remainder(a - fa, 2 * math.pi)) < math.pi / 2 for fa in _fa955):
                    continue
                for h in _nav.find_heights(mp, x, y):
                    if p510_wet_pt(mp, x, y, h):       # P510：湖框内高度 <60 的是水面 / 浅水，不算岸
                        continue
                    if h > _wz754 + 8.0:               # P754：崖，不当浅滩
                        log_every_t(m, "p754cliff", 30, f"[P754] 岸点 ({round(x)},{round(y)},z{round(h)}) 比水面高 {round(h - _wz754)} 码，是崖，不选")
                        continue
                    if z0 + _lo981 <= h <= z0 + 5.0:      # P376 重开：0.3 → 1.0，地面要明显高出水面（13:12 选的 6 码点 z21 与水面 z20 几乎同高）
                        best = (x, y, h)
                        break
                if best:
                    return best
        return None
    except Exception:   # noqa: BLE001
        return None


P809_HP = 80        # P809：水里被怪打、血量低于这个百分比就先上岸再还手
P809_MAX_S = 25     # P809：同一次「游向岸」最多持续这么久，到点放弃（避免永远不还手）


def p809_shore_first(m, st):
    """P809：14:43 Linyeshtwo 在 Wetlands (-3015,-2651,z7) 水中被 1 只 Young Wetlands Crocolisk 打了 25 秒死（战斗 / 撤退令分支都没上岸，
    还在水里换了单手武器）。游泳、10 码内有怪在打、血 <P809_HP% 时先用 P376 的 _shore_pick 找浅滩游过去，上岸后再还手。
    在 fight 循环和 common_tick 里调（早于撤退令 / 还手分支，所以 _no_attack_until 不会挡住「上岸」）。
    返回 True 表示这一 tick 用来游向岸。shortcut：只在 swimming 为真时触发；找不到浅滩就返回 False 照旧打。"""
    try:
        p = (st or {}).get("pos") or {}
        if not p or not st.get("swimming") or (st.get("life") or {}).get("state", "alive") != "alive":
            m._p809_t0 = None
            return False
        if not any((x.get("distance") or 99) <= 10 for x in (st.get("attacker_details") or [])):
            return False
        # P929①：离岸太远、剩余呼吸只够游回去时，水里被打不等血 <P809_HP，先上岸再还手（00:30 呼吸 88→8% 才返回，离岸 99 码）
        _b929 = p929_over_budget(m, st, _breath_pct(st))
        if (st.get("hp_pct") or 100) >= P809_HP and not _b929[0]:
            return False
        if _b929[0]:
            log_every_t(m, "p929fight", 10, f"[P929] 水里被打且离岸预算不够（需 {round(_b929[1])} 秒 ≥ 剩余 {round(_b929[2])} 秒），先上岸再还手")
        now = time.time()
        t0 = getattr(m, "_p809_t0", None)
        if not t0 or now - t0 > 90:                  # 90 秒没触发过：新的一次
            t0 = m._p809_t0 = now
        if now - t0 > P809_MAX_S:
            log_every_t(m, "p809max", 30, f"[P809] 游向岸已 {round(now - t0)} 秒仍在水里，放弃上岸，照常还手")
            return False
        _cur = getattr(m, "_p809_cur", None)
        if not _cur or now - _cur[3] > 12 or math.dist(_cur[:2], (p["x"], p["y"])) < 3:
            _sp = _shore_pick(m, p, [])
            if not _sp:
                log_every_t(m, "p809none", 20, "[P809] 水里被打血量低，但找不到浅滩，照常还手")
                return False
            _cur = m._p809_cur = (_sp[0], _sp[1], _sp[2], now)
            log(m.a, f"[P809] 水里被怪打（血 {round(st.get('hp_pct') or 0)}%），先上岸再还手：用地形高度找到浅滩 "
                     f"({round(_sp[0])},{round(_sp[1])},z{round(_sp[2])})，离我 {round(math.dist((_sp[0], _sp[1]), (p['x'], p['y'])))} 码")
        try:
            m.a.call("stop_follow")
        except Exception:   # noqa: BLE001
            pass
        m.a.call("move_to", x=_cur[0], y=_cur[1], z=_cur[2] + 1)
        time.sleep(1.0)
        return True
    except Exception as ex:   # noqa: BLE001
        log_every_t(m, "p809err", 300, f"[P809] 水里上岸出错：{repr(ex)[:80]}")
        return False


P929_SWIM_YPS = 4.7     # P929：游速（码 / 秒）
P929_BREATH_S = 60      # P929：呼吸总时长（秒）
P929_MARGIN_S = 10      # P929：返岸预算余量（秒）


def p929_over_budget(m, st, pct=None):
    """P929：进水 / 水中开战时按「离最近陆地点的距离」算返岸预算：离岸 d 码要 d/4.7 + 10 秒；剩余呼吸（服务器给了呼吸值按 pct×60%，
    没给按 60 秒减去入水后已游的秒数）不够就返回 (True, 需要秒数, 剩余秒数)，调用方立刻返岸。没有陆地点记录 / 出错返回 (False, 0, 0)（不拦）。
    shortcut：离岸距离用 _last_dry（入水前最后的干地点），不是真实最近岸；找不到更近的岸时偏保守。"""
    try:
        p = (st or {}).get("pos") or {}
        dry = getattr(m, "_last_dry", None)
        if not p or not dry or not (st or {}).get("swimming"):
            return False, 0, 0
        d = math.dist(dry[:2], (p["x"], p["y"]))
        need = d / P929_SWIM_YPS + P929_MARGIN_S
        if pct is None:
            _t0 = getattr(m, "_swim_tot0", None)
            rem = P929_BREATH_S - (time.time() - _t0[0] if _t0 else 0)
        else:
            rem = pct * P929_BREATH_S / 100.0
        return need >= rem, need, rem
    except Exception:   # noqa: BLE001
        return False, 0, 0


# 用户 2026-12-02「按这三条修机器人」第 1 条：服务器的 status.breath 和客户端呼吸条一致，只在头潜到水下时出现
# （cmangos-agentic PlayerbotAI.cpp 的 environment；08:15–08:58 日志里服务器多次给出 63–70%）。没有 breath = 浮在水面、满氧，
# 不再按游泳时长（P114 / P317 / P367 / P840 / P394 的计时）或 P929 的「60 秒减已游秒数」当溺水。12-02 08:18–09:22 四人浮在
# Wetlands 水塘水面（z 5.7）游了 40 多分钟，这些计时每几秒触发一次「返回岸上」、换上岸点 326 次，人一直在原地打转。
# 只剩三种情况会接管：呼吸条出现且 ≤70%、没人打却掉血、疲劳条（深海）在掉。设成 False 恢复旧的计时判断
BREATH_TRUST = True
# 第 2 条：呼吸条消失（浮上水面）后这么多秒内仍在游泳，就贴着水面直线游向最近的岸，不交回别的逻辑（goto 过深水会沿水底走，又潜下去）
SURF_SHORE_S = 60
SURF_SHORE_LOCK_S = 20  # 同一个岸点最多游这么多秒，没近 3 码就拉黑换点


def _surf_shore(m, p):
    """第 2 条：浮在水面上（没有呼吸条）、刚潜过水，贴着水面直线游向最近的岸点。接管返回 True。"""
    try:
        now = time.time()
        if now - (getattr(m, "_breath_seen_t", 0) or 0) > SURF_SHORE_S or not p:
            m._surf_tgt = None
            return False
        ban = m.__dict__.setdefault("_shore_ban", [])
        tgt = getattr(m, "_surf_tgt", None)
        if tgt and now - tgt[3] > SURF_SHORE_LOCK_S:
            if math.dist(tgt[:2], (p["x"], p["y"])) > tgt[4] - 3.0:
                ban.append(tgt[:4])
                del ban[:-8]
                log(m.a, f"[水面上岸] 岸点 ({round(tgt[0])},{round(tgt[1])}) 游了 {SURF_SHORE_LOCK_S} 秒没近 3 码，拉黑换点")
            tgt = m._surf_tgt = None
        if not tgt:
            sp = _shore_pick(m, p, ban)
            if not sp:
                return False
            tgt = m._surf_tgt = (sp[0], sp[1], sp[2], now, math.dist((sp[0], sp[1]), (p["x"], p["y"])))
            log(m.a, f"[水面上岸] 刚潜过水，贴着水面直线游向岸点 ({round(sp[0])},{round(sp[1])},z{round(sp[2])})，"
                     f"离我 {round(tgt[4])} 码")
        # 目标高度取岸点和当前水面的较高者 +1：游泳时 move_to 走 3D 直线，终点不低于水面就不会再潜下去
        m.a.call("move_to", x=tgt[0], y=tgt[1], z=max(tgt[2], p.get("z", 0)) + 1.0)
        time.sleep(1.5)
        return True
    except Exception as ex:   # noqa: BLE001
        log_every_t(m, "surfshore_err", 300, f"[水面上岸] 出错：{repr(ex)[:80]}")
        return False


P924_NONE_S = 10        # P924：呼吸值连续这么多秒都是 None（头在水面上）才把 P433 上浮计数清零
P924_LOCK_S = 40        # P924：锁定的上岸点最多游这么多秒，没上岸就解锁换路（解锁后同样时长内不再锁）


def breath_guard(m, st):
    """Remember the last dry spot; if we're under water and running out of breath, go back there.
    Returns True if it took over this tick."""
    p = st.get("pos") or {}
    if not st.get("swimming"):
        # P510：湖框内 z<60 的「不在游泳」位置是浅水 / 水面（10:46 回干点 z≈54–55 全是水），不记成干地点
        if p and not p510_wet_pt(getattr(m, "map", 0), p["x"], p["y"], p["z"]):
            m._last_dry = (p["x"], p["y"], p["z"])
            # 第 60 轮：记下最近几个相距 ≥25 码的干地点，卡在原地游泳时轮换着走
            hist = getattr(m, "_dry_hist", None)
            if hist is None:
                hist = m._dry_hist = []
            if not hist or math.dist(hist[-1][:2], (p["x"], p["y"])) >= 25:
                hist.append((p["x"], p["y"], p["z"]))
                del hist[:-6]
        m._swim_hp = None
        m._swim_tot0 = None
        m._swim_since = None
        m._p504_bk = None
        m._swim_stuck = 0
        m._swim_last_pos = None
        m._swim_anchor = None
        m._shore_ban = []
        m._shore_cur = None
        m._p433_n = 0
        m._p433_min = None
        m._p924_lock = None
        m._p924_none_t = None
        m._surf_tgt = None      # 用户 2026-12-02 第 2 条：上岸后清掉水面上岸目标
        m._p955_tgt = None      # P981：上岸后清掉 P955 目标和脱困阶梯状态
        m._p981_ref = None
        m._p981_n = 0
        return False
    pct = _breath_pct(st)
    if pct is None:                              # P433：头在水面上，上浮计数清零
        # P924①：Loch Modan 湖面一浪一浪，呼吸值时有时无，原来一出现 None 就清零，P616「第 3 次 z 没升高」永远数不到
        # （19:45–19:59 Linyeshfour 五次都是「第 1 次」）。连续 ≥P924_NONE_S 秒都是 None 才清零
        _n0 = getattr(m, "_p924_none_t", None)
        if _n0 is None:
            m._p924_none_t = _n0 = time.time()
        if time.time() - _n0 >= P924_NONE_S:
            m._p433_n = 0
            m._p433_min = None
            m._p924_lock = None
    else:
        m._p924_none_t = None
        m._breath_seen_t = time.time()           # 第 2 条：记下最近一次有呼吸条（潜在水下）的时间
    # P376：21:55 Linyeshfive 复活后首条日志就是「游泳 285 秒」。死亡期间（尸体跑、灵魂）不调 breath_guard，
    # 上次游泳留下的 _swim_tot0/_swim_since 没清零。两次调用间隔超过 20 秒说明中间没在跑（死亡、战斗接管等），
    # 计时全部作废重新开始
    _now0 = time.time()
    _gap = _now0 - (getattr(m, "_swim_call_t", 0) or 0)
    m._swim_call_t = _now0
    if _gap > 20:
        m._swim_tot0 = None
        m._swim_since = None
        m._swim_stuck = 0
        m._swim_last_pos = None
        m._swim_anchor = None
        m._swim_hp = None
    # P114：15:42 A 三人在 (-9301,1123,-19) 溺水，死前一直满血、服务器没给 breath，掉血 6 秒就死了，
    # 下面「没人打却掉血」来不及。服务器没给 breath 时按时间算：潜到入水点 6 码以下 15 秒、或游泳 40 秒，就上岸
    now = time.time()
    if not getattr(m, "_swim_since", None) and p:
        m._swim_since, m._swim_z = now, p.get("z", 0)
    # P317 重开：10:46 放宽到 75 秒后仍有 111 秒的「返回岸上」，其实角色在水边打 Murloc，计时战斗中没清零。
    # 战斗中（combat 或有攻击者）说明在水边站着打，不是在深水里渡水：计时重新开始
    if (st.get("combat") or st.get("attacker_details")) and getattr(m, "_swim_since", None):
        m._swim_since, m._swim_z = now, p.get("z", 0) if p else 0
    # P317 再重开：12:30 Linyeshfour 无战斗（战斗=False）游泳 137→174 秒，计时仍累加。服务器的 swimming 标志在岸边浅水会一直为真，
    # 位置离计时起点超过 25 码说明角色在往前走（不是原地打转），计时重新开始
    if p:
        _anc = getattr(m, "_swim_anchor", None)
        if not _anc or not getattr(m, "_swim_since", None) or now - _anc[2] > 300:
            m._swim_anchor = (p["x"], p["y"], now)
        elif math.dist(_anc[:2], (p["x"], p["y"])) >= 25:
            m._swim_anchor = (p["x"], p["y"], now)
            m._swim_since, m._swim_z = now, p.get("z", 0)
    swim_s = now - (getattr(m, "_swim_since", None) or now)
    diving = bool(p) and p.get("z", 0) < (getattr(m, "_swim_z", 0) or 0) - 6
    # P317：10:35–10:37 全队过 Duskwood 水域时同时游 46–155 秒、0 死、满血：水面游泳不会溺水（只有头在水下才有呼吸条），
    # 40 秒的水面超时把正常渡水的人拽回岸边来回折腾。水面游泳（没潜下去）放宽到 75 秒，潜水仍 15 秒
    timed_out = not BREATH_TRUST and pct is None and ((diving and swim_s >= 15) or swim_s >= 75)
    # P367：17:16:42–49 Linyeshthree 赶路穿水域，7 秒内 90→0% 溺水死。赶路时每挪 25 码 _swim_since 就重置（P317），
    # 连续在水里 60 秒以上也永远不超时，等掉血才触发已来不及（每 2–3 秒掉 27%）。另记一个只在上岸时清零的累计计时：
    # 服务器没给呼吸值时，连续游泳 ≥40 秒且比入水点低 ≥3 码、或连续游泳 ≥90 秒，就提前往岸上走
    if p:
        _t0 = getattr(m, "_swim_tot0", None)
        if not _t0:
            _t0 = m._swim_tot0 = (now, p.get("z", 0))
        _tot_s = now - _t0[0]
        # P840：40 → 30、90 → 60（09:5x 队长游 594–1090 秒、队员溺水，没呼吸值时更早上岸）
        if not BREATH_TRUST and pct is None and ((p.get("z", 0) < _t0[1] - 3 and _tot_s >= 30) or _tot_s >= 60
                            or (_tot_s >= 20 and in_wet_nogo(getattr(m, "map", 0), (p["x"], p["y"])))):   # P394；P501：40 → 20（02:45 全队 17 秒内致死）
            timed_out = True
            swim_s = max(swim_s, _tot_s)
            diving = diving or p.get("z", 0) < _t0[1] - 3
    # P54：服务器常不给 breath，11:38 圣骑士 hp 100→0 没触发这里。游泳时没有攻击者却在掉血 = 溺水，马上上岸
    hp = st.get("hp_pct", 100)
    prev = getattr(m, "_swim_hp", None)
    m._swim_hp = hp
    drowning = prev is not None and hp is not None and hp < prev - 3 and not (st.get("attacker_details") or [])
    # 第 1 条：疲劳条（深海）在掉也要回岸；服务器只在疲劳条出现时给 fatigue
    _fat = isinstance(st.get("fatigue"), dict) and st["fatigue"].get("state") == "draining"
    if _fat and not timed_out:
        timed_out = True
        log_every_t(m, "fatigue", 10, f"[疲劳] 深海疲劳条在掉（剩 {st['fatigue'].get('remaining_sec')} 秒），回岸")
    _p929 = False
    if not drowning and not timed_out and (pct is not None or not BREATH_TRUST):   # 第 1 条：没有呼吸条不算返岸预算
        _p929, _need929, _rem929 = p929_over_budget(m, st, pct)      # P929①：离岸太远、剩余呼吸只够游回去，立刻返岸
        if _p929:
            log_every_t(m, "p929bud", 10, f"[P929] 离陆地 {round(_need929)} 秒路程（含 {P929_MARGIN_S} 秒余量）≥ 剩余呼吸约 {round(_rem929)} 秒"
                                          f"（呼吸 {'-' if pct is None else round(pct)}%），立刻返岸")
    if not drowning and not timed_out and not _p929 and (pct is None or pct > 70):   # P394：60 → 70
        # 第 2 条：刚潜过水、现在浮在水面上，贴着水面游上岸，不交回会沿水底走的 goto
        if BREATH_TRUST and pct is None and _surf_shore(m, p):
            return True
        return False
    dry = getattr(m, "_last_dry", None)
    why = "在水里没人打却掉血" if drowning else "深海疲劳条在掉" if _fat else \
        (f"游泳 {round(swim_s)} 秒（{'潜到水下' if diving else '服务器没给呼吸值'}）" if timed_out
         else "[P929] 离岸预算不够" if pct is None or (_p929 and pct > 70)
         else f"呼吸只剩 {round(pct)}%")
    log_every_t(m, "p955ret", 10, f"{why}，返回岸上避免溺水")   # P955：原来每 tick 一行（每小时 58 行），限 10 秒一行
    try:                                          # P616：水里每 5 秒一行 z 和离最近陆地点的距离，复查用
        _d616 = getattr(m, "_last_dry", None)
        log_every_t(m, "p616w", 5, f"[P616][水里] z={round(p.get('z', 0), 1)} 呼吸={'-' if pct is None else round(pct)}% "
                                   f"离最近陆地点 {round(math.dist(_d616[:2], (p['x'], p['y']))) if _d616 and p else '?'} 码")
    except Exception:   # noqa: BLE001
        pass
    # P376：21:51 Linyeshfive「游泳 42 秒，返回岸上」后 70 秒仍溺水死：run.log 里 breath_guard 的 move_to 被跟随线程打断
    # （跟随队长把人拽回水里）。发 move_to 前先解除跟随，move_to 才不会被覆盖
    try:
        m.a.call("stop_follow")
    except Exception:   # noqa: BLE001
        pass
    # 第 60 轮：06:53–07:05 a2/a3/a5 在 (-10239,702,21) 游泳 750+ 秒，位置不动，move_to 最近干地点
    # （就在脚边）每次都没效果。位置 3 次调用内挪动不到 4 码就视为卡住，改走更早的干地点（由远到近轮换）
    # P433：头在水下（服务器给了呼吸值）时第一步是垂直上浮：水面游泳不会溺水（P317），横着游去「浅滩」反而在湖底多耗氧。
    # 连续 4 次上浮呼吸都没回升（比最低值高不到 3 个百分点）才退回下面的找岸逻辑
    if pct is not None and p:
        _mn = getattr(m, "_p433_min", None)
        if _mn is None or pct < _mn:
            m._p433_min = pct
        if pct > (getattr(m, "_p433_min", pct) or 0) + 3:
            m._p433_n = 0                        # 呼吸在回升，上浮有效
        m._p433_n = getattr(m, "_p433_n", 0) + 1
        # P616：12:51 灯塔下水后 P433 上浮 3 次呼吸 67→50%、z 没升，之后 110 秒没人把人带出水，两人溺水。
        # 第 1 次记下 z，第 3 次 z 还没升高 ≥1 码就判上浮无效，不再垂直上浮，直接走下面的找岸逻辑
        try:
            if m._p433_n == 1:
                m._p616_z0 = p.get("z", 0)
            elif m._p433_n == 3 and p.get("z", 0) < (getattr(m, "_p616_z0", 0) or 0) + 1.0:
                m._p433_n = 99
                log(m.a, f"[P616] 上浮 2 次 z 没升高（{round(getattr(m, '_p616_z0', 0), 1)}→{round(p.get('z', 0), 1)}），"
                         f"不再垂直上浮，改朝最近的岸游")
        except Exception:   # noqa: BLE001
            pass
        if m._p433_n <= 4:
            log_every_t(m, "p433up", 5, f"[P433] 呼吸只剩 {round(pct)}%，先垂直上浮到水面（第 {m._p433_n} 次）")
            m.a.call("move_to", x=p["x"], y=p["y"], z=p["z"] + 30)
            time.sleep(1.2)
            return True
        # P924②：上浮无效后，19:58–20:11 P376 / P504 每 2–5 秒换一个 12–30 码外的浅滩点（同秒多路抢），一直没出水。
        # 呼吸 <70% 时一次选定最近的陆地点，锁定到上岸（不再游泳）/ 呼吸 <15% / P924_LOCK_S 秒，期间不另选目标
        try:
            _lk = getattr(m, "_p924_lock", None)
            if _lk and (time.time() - _lk[3] > P924_LOCK_S or pct < 15):
                log(m.a, f"[P924] 锁定的上岸点 ({round(_lk[0])},{round(_lk[1])}) {round(time.time() - _lk[3])} 秒没上岸（呼吸 {round(pct)}%），解锁换路")
                m._p924_lock = _lk = None
                m._p924_unlock_t = time.time()
            if not _lk and (pct < 70 or _p929) and time.time() - getattr(m, "_p924_unlock_t", 0) > P924_LOCK_S:
                _sp924 = _shore_pick(m, p, [])
                if _sp924:
                    m._p924_lock = _lk = (_sp924[0], _sp924[1], _sp924[2], time.time())
                    log(m.a, f"[P924] 呼吸 {round(pct)}%，锁定最近的陆地 ({round(_sp924[0])},{round(_sp924[1])},z{round(_sp924[2])})，"
                             f"离我 {round(math.dist((_sp924[0], _sp924[1]), (p['x'], p['y'])))} 码，直到上岸不换点")
            if _lk:
                m.a.call("move_to", x=_lk[0], y=_lk[1], z=_lk[2] + 1)
                time.sleep(1.5)
                return True
        except Exception as ex924:   # noqa: BLE001
            log_every_t(m, "p924err", 300, f"[P924] 锁定上岸点出错：{repr(ex924)[:80]}")
    lp = getattr(m, "_swim_last_pos", None)
    if p and lp and math.dist(lp[:2], (p["x"], p["y"])) < 4:
        m._swim_stuck = getattr(m, "_swim_stuck", 0) + 1
    else:
        m._swim_stuck = 0
    m._swim_last_pos = (p["x"], p["y"]) if p else None
    # P981（C）：脱困阶梯，放在所有找岸分支（P924 之后的 P955 / P754 / P510 / P376，它们有目标时每 tick 提前 return）之前。
    # 游泳（累计计时，战斗不清零）≥120 秒、60 秒内位移 <5 码、没呼吸值：每 20 秒一步——先 unstuck（自己 600 秒冷却，冷却中跳过），
    # 再「跳一下 + move_to 最近岸点」并把 move_to 返回值记进日志（弄清是服务器不接受水面起点还是目标不可达）。
    # 期限：只在 pct=None 时生效，上岸 / 服务器给呼吸值后自动清零；不阻止任何移动，出错只记日志。
    _sw981 = swim_s
    try:
        _sw981 = max(swim_s, (now - m._swim_tot0[0]) if getattr(m, "_swim_tot0", None) else 0)
        if p and pct is None and _sw981 >= 120:
            _r981 = getattr(m, "_p981_ref", None)
            if not _r981:
                m._p981_ref = (time.time(), p["x"], p["y"], False)
            elif time.time() - _r981[0] >= 60:
                m._p981_ref = (time.time(), p["x"], p["y"], math.dist(_r981[1:3], (p["x"], p["y"])) < 5)
            _r981 = m._p981_ref
            if _r981[3] and time.time() - getattr(m, "_p981_t", 0) > 20:
                m._p981_t = time.time()
                m._p981_n = getattr(m, "_p981_n", 0) + 1
                if time.time() - getattr(m, "_p981_us", 0) > 600:
                    m._p981_us = time.time()
                    _ru981 = m.a.call("unstuck")
                    log(m.a, f"[P981] 游泳 {round(_sw981)} 秒、60 秒位移 <5 码，unstuck（第 {m._p981_n} 步）：{str(_ru981)[:80]}")
                else:
                    _sp981 = _shore_pick(m, p, list(getattr(m, "_shore_ban", None) or []))
                    m.a.call("jump", mode="forward")
                    if _sp981:
                        _rm981 = m.a.call("move_to", x=_sp981[0], y=_sp981[1], z=_sp981[2] + 1)
                        log(m.a, f"[P981] 游泳 {round(_sw981)} 秒仍不动，跳跃 + move_to 近岸点 ({round(_sp981[0])},{round(_sp981[1])},z{round(_sp981[2])}) "
                                 f"离 {round(math.dist((_sp981[0], _sp981[1]), (p['x'], p['y'])))} 码，move_to 返回：{str(_rm981)[:80]}（第 {m._p981_n} 步）")
                    else:
                        log(m.a, f"[P981] 游泳 {round(_sw981)} 秒仍不动，跳跃，附近找不到岸点（第 {m._p981_n} 步）")
                return True
        else:
            m._p981_ref = None
    except Exception as _ex981:   # noqa: BLE001
        log_every_t(m, "p981err", 300, f"[P981] 脱困阶梯出错：{repr(_ex981)[:80]}")
    try:
        # P955：游泳 ≥45 秒、20 秒内位移 <3 码，不等 180 秒直接走下面的 unstuck（第 2 次起先跳一下再 unstuck）
        # P981（D）：原来要求离入水点 ≤20 码，入水点常在 30–43 码外，永远不触发；改成只看自己 20 秒内的位移
        _s955 = False
        if p and pct is None and _sw981 >= 45:
            _r955 = getattr(m, "_p955_ref", None)
            if not _r955 or time.time() - _r955[0] > 60:
                m._p955_ref = (time.time(), p["x"], p["y"])
            elif time.time() - _r955[0] >= 20:
                _mv955 = math.dist(_r955[1:3], (p["x"], p["y"]))
                m._p955_ref = (time.time(), p["x"], p["y"])
                _s955 = _mv955 < 3.0
        else:
            m._p955_ref = None
        if _s955 and time.time() - getattr(m, "_p840_t", 0) > 20:
            m._p840_t = time.time()
            m._p955_n = getattr(m, "_p955_n", 0) + 1
            if m._p955_n >= 2:
                m.a.call("jump", mode="forward")
            _r955u = m.a.call("unstuck")
            log(m.a, f"[P955] 游泳 {round(_sw981)} 秒、20 秒位移 <3 码，提前 unstuck（第 {m._p955_n} 次）：{str(_r955u)[:60]}")
            return True
    except Exception as _ex955u:   # noqa: BLE001
        log_every_t(m, "p955uerr", 300, f"[P955] 提前脱困出错：{repr(_ex955u)[:80]}")
    # P981（C）：P840 的读炉石 / unstuck 整段提到找岸逻辑之前（原来在 1971 行，P955 / P754 / P510 有目标时每 tick return True，永远轮不到）
    try:
        # （提前后加了「60 秒位移 <5 码」条件：游泳赶路穿大湖不触发炉石）
        if p and pct is None and _sw981 >= 180 and (getattr(m, "_p981_ref", None) or (0, 0, 0, False))[3] \
                and time.time() - getattr(m, "_p840_t", 0) > 60:
            m._p840_t = time.time()
            m._p840_n = getattr(m, "_p840_n", 0) + 1
            if m._p840_n >= 3 and not st.get("combat") and time.time() - getattr(m, "_p840_hs", 0) > 1800:
                m._p840_hs = time.time()
                m._p840_n = 0
                _r840 = m.a.call("use_item", item="Hearthstone")
                log(m.a, f"[P840] 游泳 {round(_sw981)} 秒原地卡住 {m._swim_stuck} 次、unstuck 无效，读炉石脱困：{str(_r840)[:80]}")
                time.sleep(13)
                return True
            _r840 = m.a.call("unstuck")
            log(m.a, f"[P840] 游泳 {round(_sw981)} 秒原地卡住 {m._swim_stuck} 次，调 unstuck（第 {m._p840_n} 次）：{str(_r840)[:80]}")
            return True
    except Exception as _ex840:   # noqa: BLE001
        log_every_t(m, "p840err", 300, f"[P840] 游泳脱困出错：{repr(_ex840)[:80]}")
    # P376 重开：先用地形高度找真正能走上去的浅滩（见 _shore_pick）；同一个点 25 秒还没上岸或原地不动就拉黑换点
    if p:
        _ban = m.__dict__.setdefault("_shore_ban", [])
        _cur = getattr(m, "_shore_cur", None)
        # P504：06:43–06:44 Duskwood (-10023,-181) 呼吸 70%→0 期间 4 次选 12–24 码外的浅滩点都没游到，溺水。
        # ①呼吸 <50% 不再选新点：沿来路回最近的干地点（_last_dry）直线走；②选点后 6 秒内离点没近 3 码就拉黑换方向
        if _cur and time.time() - _cur[3] > 6 and len(_cur) > 4:
            _dnow = math.dist((_cur[0], _cur[1]), (p["x"], p["y"]))
            if _dnow > _cur[4] - 3.0:
                log(m.a, f"[P504] 往浅滩 ({round(_cur[0])},{round(_cur[1])}) 游了 {round(time.time() - _cur[3])} 秒没近 3 码"
                         f"（{round(_cur[4])}→{round(_dnow)} 码），拉黑换点")
                _ban.append(_cur[:4])
                del _ban[:-8]
                m._shore_cur = _cur = None
        _dry504 = getattr(m, "_last_dry", None)
        # P510：回干点本身在湖框内水面（z<60）就作废，用 _dry_hist 里最近的真陆地点；都没有就走下面的浅滩 / 直线上岸
        if _dry504 and p510_wet_pt(getattr(m, "map", 0), _dry504[0], _dry504[1], _dry504[2]):
            _ok510 = [h for h in (getattr(m, "_dry_hist", None) or [])
                      if not p510_wet_pt(getattr(m, "map", 0), h[0], h[1], h[2])]
            _dry504 = min(_ok510, key=lambda h: math.dist(h[:2], (p["x"], p["y"]))) if _ok510 else None
            log_every_t(m, "p510dry", 10, f"[P510] 回干点在湖框水面（z<{LAKE_LAND_Z}），"
                                          f"{'改用陆地点 ' + str((round(_dry504[0]), round(_dry504[1]))) if _dry504 else '没有陆地点，改找岸'}")
        # P510 第 2 条：已有 ≥2 个浅滩点失败（拉黑）就不再换点，不带黑名单直接朝最近的陆地格游
        if len(_ban) >= 2 and not _cur:
            # P955：18:34 a4 离岸 8 码，P376/P754/P510 轮流选同一片岸点游 150 秒。没呼吸值（pct=None）时，先换一个与失败点方向夹角 ≥90°、
            # ≥30 码外的岸点，锁定 25 秒（到点或找不到就照旧走下面的 P754 / P510，不阻止）；服务器给了呼吸值后不触发
            try:
                if pct is None:
                    _t955 = getattr(m, "_p955_tgt", None)
                    if not _t955 or time.time() - _t955[3] > 25:
                        # P981（A）：目标到期没近 ≥5 码就进 _shore_ban（保留最近 8 个），下次 avoid=True 换方向；原来从不进 ban，110 次同一个点
                        if _t955 and len(_t955) > 4 and math.dist((_t955[0], _t955[1]), (p["x"], p["y"])) > _t955[4] - 5.0:
                            _ban.append(_t955[:4])
                            del _ban[:-8]
                            log_every_t(m, "p981ban", 10, f"[P981] P955 目标 ({round(_t955[0])},{round(_t955[1])}) 25 秒没近 5 码，拉黑（ban 共 {len(_ban)} 个）")
                        _t955 = m._p955_tgt = None
                        if time.time() - getattr(m, "_p955_t", 0) > 25:        # 上一个目标过期后冷却 25 秒再选，期间走旧逻辑
                            _s955 = _shore_pick(m, p, _ban, avoid=True)
                            if _s955:
                                _t955 = m._p955_tgt = (_s955[0], _s955[1], _s955[2], time.time(),
                                                       math.dist((_s955[0], _s955[1]), (p["x"], p["y"])))
                                m._p955_t = time.time()
                                log(m.a, f"[P955] 浅滩点已失败 {len(_ban)} 个，换方向沿岸游到 ({round(_s955[0])},{round(_s955[1])},z{round(_s955[2])})，"
                                         f"离我 {round(math.dist((_s955[0], _s955[1]), (p['x'], p['y'])))} 码")
                    if _t955:
                        m.a.call("move_to", x=_t955[0], y=_t955[1], z=_t955[2] + 1)
                        time.sleep(1.5)
                        return True
            except Exception as _ex955:   # noqa: BLE001
                log_every_t(m, "p955err", 300, f"[P955] 换方向出错：{repr(_ex955)[:80]}")
            # P754：浅滩点失败 ≥2 个后，不再重选同一个崖点，改游回入水点（_dry504，必然能走上去）；够不着（_p504_fail 冷却中）才走下面的直线
            if _dry504 and time.time() >= getattr(m, "_p504_fail", 0) and m._swim_stuck < 8 \
                    and math.dist((_dry504[0], _dry504[1]), (p["x"], p["y"])) < 250:
                log_every_t(m, "p754dry", 5, f"[P754] 浅滩点已失败 {len(_ban)} 个，改游回入水点 "
                                             f"({round(_dry504[0])},{round(_dry504[1])},z{round(_dry504[2])})，离我 "
                                             f"{round(math.dist((_dry504[0], _dry504[1]), (p['x'], p['y'])))} 码")
                m.a.call("move_to", x=_dry504[0], y=_dry504[1], z=_dry504[2] + 1)
                time.sleep(1.5)
                return True
            _sp510 = _shore_pick(m, p, [])
            if _sp510:
                log_every_t(m, "p510str", 5, f"[P510] 浅滩点已连续失败 {len(_ban)} 个，不再换点，"
                                             f"直线朝最近的陆地 ({round(_sp510[0])},{round(_sp510[1])},z{round(_sp510[2])}) 游")
                m.a.call("move_to", x=_sp510[0], y=_sp510[1], z=_sp510[2] + 1)
                time.sleep(1.5)
                return True
        # 10:40:20 Linyeshtwo 在 Redridge 湖 (-9274,-2408) 溺水：呼吸 45%→0 的 35 秒里一直「沿来路回干地点 (-9275,-2402)」，
        # 干地点就在 5 码外却始终没游上去（多半在码头 / 桥面上，从水下够不着），队长就在 10 码外的岸上。
        # 回干地点 6 秒没近 2 码就判为够不着：60 秒内不再走这条，队长在岸上、80 码内就直接游去队长身边，否则往下找浅滩
        _bk = getattr(m, "_p504_bk", None)
        if _dry504 and pct is not None and pct < 50 and time.time() >= getattr(m, "_p504_fail", 0):
            _dd504 = math.dist((_dry504[0], _dry504[1]), (p["x"], p["y"]))
            if not _bk or _bk[:2] != (_dry504[0], _dry504[1]):
                m._p504_bk = (_dry504[0], _dry504[1], time.time(), _dd504)
            elif time.time() - _bk[2] > 6 and (_dd504 > _bk[3] - 2 or (_dd504 < 8 and time.time() - _bk[2] > 10)):
                # 10:48 第二次：干地点 (-9248,-2409) 在 5 码内越游越近但 30 秒一直没出水（干地点本身在湖框浅水 z≈55），也算够不着
                m._p504_fail = time.time() + 60
                m._p504_bk = None
                log(m.a, f"[P504] 回干地点 ({round(_dry504[0])},{round(_dry504[1])}) 游了 {round(time.time() - _bk[2])} 秒"
                         f"没近 2 码（{round(_bk[3])}→{round(_dd504)} 码），够不着，换路上岸")
        if pct is not None and time.time() < getattr(m, "_p504_fail", 0):
            try:
                _pt = getattr(m, "_party", None)
                _ld = getattr(_pt, "leader", None)
                _lp = (_ld.st or {}).get("pos") if _ld is not None and _ld is not m else None
                if _lp and not (_ld.st or {}).get("swimming") \
                        and math.dist((_lp["x"], _lp["y"]), (p["x"], p["y"])) <= 80:
                    log_every_t(m, "p504ldr", 5, f"[P504] 队长在岸上 "
                                f"{round(math.dist((_lp['x'], _lp['y']), (p['x'], p['y'])))} 码外，游去队长身边")
                    m.a.call("move_to", x=_lp["x"], y=_lp["y"], z=_lp["z"] + 2)
                    time.sleep(1.5)
                    return True
            except Exception:   # noqa: BLE001
                pass
        if pct is not None and pct < 50 and _dry504 and not _cur and time.time() >= getattr(m, "_p504_fail", 0) \
                and math.dist((_dry504[0], _dry504[1]), (p["x"], p["y"])) < 250:
            log_every_t(m, "p504back", 5, f"[P504] 呼吸只剩 {round(pct)}%，不再选新浅滩，沿来路回干地点 "
                                          f"({round(_dry504[0])},{round(_dry504[1])})")
            m.a.call("move_to", x=_dry504[0], y=_dry504[1], z=_dry504[2] + 1)
            time.sleep(1.5)
            return True
        # P433：选定后至少锁定 12 秒再换（14:14 每 2–5 秒换一个点，从没真正往一个点游）
        if _cur and (time.time() - _cur[3] > 25 or (m._swim_stuck >= 2 and time.time() - _cur[3] > 12)):
            _ban.append(_cur[:4])
            del _ban[:-8]
            m._shore_cur = _cur = None
        if not _cur:
            _sp = _shore_pick(m, p, _ban)
            if _sp:
                _cur = m._shore_cur = (_sp[0], _sp[1], _sp[2], time.time(),
                                       math.dist((_sp[0], _sp[1]), (p["x"], p["y"])))
                log(m.a, f"[P376] 用地形高度找到浅滩 ({round(_sp[0])},{round(_sp[1])},z{round(_sp[2])})，"
                         f"离我 {round(math.dist((_sp[0], _sp[1]), (p['x'], p['y'])))} 码，往那里游")
        if _cur:
            m.a.call("move_to", x=_cur[0], y=_cur[1], z=_cur[2] + 1)
            time.sleep(2)
            return True
    # P840：09:42 起队长在 Loch Modan 南湖 (-5250,-3230) z=295.7 原地「游泳 N 秒」780 秒不动（呼吸 -%、离陆地 0 码、血量 100%），
    # 「原地游泳卡住（第 3 次）」每 14 秒重复，move_to 一直没效果，队伍没人带，队员在水里战斗溺水 3 人次。
    # 游泳 ≥120 秒、原地卡住 ≥6 次、服务器没给呼吸值：每 60 秒调一次 unstuck，第 3 次起读炉石（脱战、30 分钟内最多一次）
    try:
        if p and pct is None and swim_s >= 180 and time.time() - getattr(m, "_p840_t", 0) > 60:
            m._p840_t = time.time()
            m._p840_n = getattr(m, "_p840_n", 0) + 1
            if m._p840_n >= 3 and not st.get("combat") and time.time() - getattr(m, "_p840_hs", 0) > 1800:
                m._p840_hs = time.time()
                m._p840_n = 0
                _r840 = m.a.call("use_item", item="Hearthstone")
                log(m.a, f"[P840] 游泳 {round(swim_s)} 秒原地卡住 {m._swim_stuck} 次、unstuck 无效，读炉石脱困：{str(_r840)[:80]}")
                time.sleep(13)
                return True
            _r840 = m.a.call("unstuck")
            log(m.a, f"[P840] 游泳 {round(swim_s)} 秒原地卡住 {m._swim_stuck} 次，调 unstuck（第 {m._p840_n} 次）：{str(_r840)[:80]}")
            return True
    except Exception as _ex840:   # noqa: BLE001
        log_every_t(m, "p840err", 300, f"[P840] 游泳脱困出错：{repr(_ex840)[:80]}")
    hist = getattr(m, "_dry_hist", None) or []
    if m._swim_stuck >= 3 and (hist or p):
        if hist:
            far = sorted(hist, key=lambda h: -math.dist(h[:2], (p["x"], p["y"])))
            pick = far[(m._swim_stuck // 3 - 1) % len(far)]
            # P935：09:37–09:45 Halloran 湖边 _swim_stuck 每次回到 3，同一个 (-3748,-732) 被「改走」约 30 次，位置不动。
            # 同一目标累计 2 次失败就换别的干地点（优先与失败点方向不同、离我最近的）；30 分钟后解除，全被挡住就照旧不阻止
            try:
                _f935 = m.__dict__.setdefault("_p935_fail", {})
                _k935 = (round(pick[0]), round(pick[1]))
                for _k in [k for k, v in _f935.items() if time.time() - v[1] > 1800]:
                    del _f935[_k]
                _n935 = _f935.get(_k935, (0, 0))[0] + 1
                _f935[_k935] = (_n935, time.time())
                if _n935 > 2:
                    _alt935 = [h for h in hist if _f935.get((round(h[0]), round(h[1])), (0, 0))[0] < 2
                               and math.dist(h[:2], (p["x"], p["y"])) > 4]
                    if _alt935:
                        pick = min(_alt935, key=lambda h: math.dist(h[:2], (p["x"], p["y"])))
                        _ka = (round(pick[0]), round(pick[1]))
                        _f935[_ka] = (_f935.get(_ka, (0, 0))[0] + 1, time.time())
                        log_every_t(m, "p935alt", 10, f"[P935] 改走目标 {_k935} 已失败 {_n935 - 1} 次，换干地点 "
                                                      f"({round(pick[0])},{round(pick[1])})")
                    else:
                        log_every_t(m, "p935all", 60, "[P935] 所有干地点都失败过，不阻止，照旧改走")
            except Exception as _ex935:   # noqa: BLE001
                log_every_t(m, "p935err", 300, f"[P935] 换改走目标出错：{repr(_ex935)[:80]}")
        else:                                    # 没有干地点记录（一直在水里）：往 8 个方向轮流走 40 码
            ang = (m._swim_stuck // 3) * math.pi / 4
            pick = (p["x"] + 40 * math.cos(ang), p["y"] + 40 * math.sin(ang), p["z"])
        log(m.a, f"原地游泳卡住（第 {m._swim_stuck} 次），改走 ({round(pick[0])},{round(pick[1])})")
        m.a.call("move_to", x=pick[0], y=pick[1], z=pick[2] + 2)
        # P205：17:18 战士在 (-9705,562) 一带水边 12 次改走点仍在水里。卡 ≥6 次后（每 3 次一回）改去队长身边（队长在岸上才算），
        # 干地点记录都在水边时这是唯一已知的陆地
        if m._swim_stuck >= 6 and m._swim_stuck % 3 == 0:
            try:
                _pt = getattr(m, "_party", None)
                _ld = getattr(_pt, "leader", None)
                _lp = (_ld.st or {}).get("pos") if _ld is not None and _ld is not m else None
                if _lp and not (_ld.st or {}).get("swimming"):
                    log(m.a, f"[P205] 游泳卡住 {m._swim_stuck} 次，改去队长身边 ({round(_lp['x'])},{round(_lp['y'])})")
                    m.a.call("stop_follow")
                    m.a.call("move_to", x=_lp["x"], y=_lp["y"], z=_lp["z"] + 2)
            except Exception:   # noqa: BLE001
                pass
    elif dry:
        m.a.call("move_to", x=dry[0], y=dry[1], z=dry[2] + 2)
    else:
        m.a.call("move_to", x=p["x"], y=p["y"], z=p["z"] + 20)   # just swim up
    # P205 B：18:25–18:34 Linyeshthree 位置在动（不算「原地卡住」）却连续游泳 521 秒、一直没上岸（run.log 里 863 条）。
    # 游泳满 120 秒还没上岸，每 30 秒改去队长身边（队长在岸上才算）
    if swim_s >= 120 and time.time() - getattr(m, "_p205b_t", 0) > 30:
        m._p205b_t = time.time()
        try:
            _pt = getattr(m, "_party", None)
            _ld = getattr(_pt, "leader", None)
            _lp = (_ld.st or {}).get("pos") if _ld is not None and _ld is not m else None
            if _lp and not (_ld.st or {}).get("swimming"):
                log(m.a, f"[P205] 游泳 {round(swim_s)} 秒还没上岸，改去队长身边 ({round(_lp['x'])},{round(_lp['y'])})")
                m.a.call("stop_follow")
                m.a.call("move_to", x=_lp["x"], y=_lp["y"], z=_lp["z"] + 2)
        except Exception:   # noqa: BLE001
            pass
    time.sleep(2)
    return True


# ---------------- party healing ----------------
def p510_ashore(m, st):
    """P510 第 3 条：游泳累计 ≥20 秒、或在湖框内 z<60（水面 / 水里）、且没有怪在打我时，不协助 / 拉怪 / 拾取，先上岸。
    直接朝最近的陆地格游（湖框内要求高度 ≥60）。被打时照常还手（P486）。返回 True 表示这一 tick 用来上岸。"""
    try:
        if st.get("attacker_details"):
            return False
        p = st.get("pos") or {}
        if not p:
            return False
        # P611：12:08 Linyeshthree 停在湖底 (-9380,-2135,z46)，服务器 swimming 标志不为真时这里直接放行，
        # 之后开锁 / 制作 / 绷带 52 秒后溺水。湖框内 z<55（明显在水面下）不看 swimming 标志，也先上岸
        _sub611 = in_wet_nogo(getattr(m, "map", 0), (p["x"], p["y"])) \
            and p.get("z", 99) < wet_surface_z(getattr(m, "map", 0), (p["x"], p["y"])) - 2.0
        if not st.get("swimming") and not _sub611:
            return False
        if _sub611 and not st.get("swimming"):
            log_every_t(m, "p611sub", 10, f"[P611] 湖框内 z={round(p['z'], 1)}（水面下）但服务器没标游泳，不开锁 / 制作 / 绷带，先上岸")
        _t0 = getattr(m, "_swim_tot0", None)
        _long = bool(_t0) and time.time() - _t0[0] >= 20
        # shortcut: 只在湖框内生效（别处渡水赶路不拦），其它水域有需要再放开
        if not in_wet_nogo(getattr(m, "map", 0), (p["x"], p["y"])) \
                or not (_long or p["z"] < wet_land_z(getattr(m, "map", 0), (p["x"], p["y"]))):
            return False
        _sp = _shore_pick(m, p, [])
        if not _sp:
            # P754：附近没有能爬上去的岸点（崖点被拒）时，游回入水点（真陆地）而不是放行去协助 / 拉怪
            _d754 = getattr(m, "_last_dry", None)
            if _d754 and not p510_wet_pt(getattr(m, "map", 0), _d754[0], _d754[1], _d754[2]) \
                    and math.dist((_d754[0], _d754[1]), (p["x"], p["y"])) < 250:
                log_every_t(m, "p754ash", 10, f"[P754] 附近没有能爬上去的岸点，游回入水点 ({round(_d754[0])},{round(_d754[1])},z{round(_d754[2])})")
                m.a.call("move_to", x=_d754[0], y=_d754[1], z=_d754[2] + 1)
                time.sleep(1.0)
                return True
            return False
        # P754：已有 ≥2 个浅滩点失败（breath_guard 拉黑）时，P510 上岸也改游回入水点，不再朝同一个崖点游
        _d754b = getattr(m, "_last_dry", None)
        if len(getattr(m, "_shore_ban", None) or []) >= 2 and _d754b \
                and not p510_wet_pt(getattr(m, "map", 0), _d754b[0], _d754b[1], _d754b[2]) \
                and math.dist((_d754b[0], _d754b[1]), (p["x"], p["y"])) < 250:
            log_every_t(m, "p754ash2", 10, f"[P754] 浅滩点已失败 {len(m._shore_ban)} 个，P510 上岸改游回入水点 "
                                           f"({round(_d754b[0])},{round(_d754b[1])},z{round(_d754b[2])})")
            m.a.call("move_to", x=_d754b[0], y=_d754b[1], z=_d754b[2] + 1)
            time.sleep(1.0)
            return True
        log_every_t(m, "p510ash", 10, f"[P510] 游泳中（{round(time.time() - _t0[0]) if _t0 else 0} 秒，z={round(p['z'], 1)}），"
                                      f"不协助 / 拉怪 / 拾取，先朝陆地 ({round(_sp[0])},{round(_sp[1])},z{round(_sp[2])}) 上岸")
        m.a.call("move_to", x=_sp[0], y=_sp[1], z=_sp[2] + 1)
        time.sleep(1.0)
        return True
    except Exception as ex:   # noqa: BLE001
        log_every_t(m, "p510err", 300, f"[P510] 上岸出错：{repr(ex)[:100]}")
        return False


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
