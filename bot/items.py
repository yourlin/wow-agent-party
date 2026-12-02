"""Equipment evaluation: who can use an item, is it an upgrade, who should get it."""
import functools

# armor subclass ids: 1 cloth 2 leather 3 mail 4 plate 6 shield
ARMOR = {
    "warrior": {1, 2, 3, 6}, "paladin": {1, 2, 3, 6}, "rogue": {1, 2},
    "priest": {1}, "mage": {1}, "warlock": {1}, "hunter": {1, 2}, "druid": {1, 2},
    "shaman": {1, 2, 6},
}
# best armor type a class should prefer (pre-40)
PRIMARY_ARMOR = {"warrior": 3, "paladin": 3, "rogue": 2, "priest": 1, "mage": 1,
                 "warlock": 1, "hunter": 2, "druid": 2, "shaman": 2}
# weapon subclass ids
WEAPON = {
    "warrior": {0, 1, 2, 3, 4, 5, 6, 7, 8, 10, 13, 15, 16, 18},
    "paladin": {0, 1, 4, 5, 6, 7, 8},
    "rogue": {2, 3, 4, 7, 13, 15, 16, 18},
    "priest": {4, 10, 15, 19},
    "mage": {7, 10, 15, 19},
    "warlock": {7, 10, 15, 19},
}
# stats each class values (for tie-break / "适配")
WANTS = {
    "warrior": {"str", "sta", "agi"}, "paladin": {"str", "sta", "int"},
    "rogue": {"agi", "sta", "str"}, "priest": {"int", "spi", "sta"},
    "mage": {"int", "spi", "sta"}, "warlock": {"int", "sta", "spi"},
}
SLOT_GROUPS = {"finger": ["finger1", "finger2"], "trinket": ["trinket1", "trinket2"],
               "one_hand": ["main_hand"], "weapon": ["main_hand"], "two_hand": ["main_hand"],
               "main_hand": ["main_hand"], "off_hand": ["off_hand"], "shield": ["off_hand"],
               "holdable": ["off_hand"], "held_in_off_hand": ["off_hand"], "off_hand_shield": ["off_hand"],
               "ranged": ["ranged"], "thrown": ["ranged"],
               "robe": ["chest"], "chest": ["chest"]}
# 2026-11-21：item_info 给副手物品的 slot 是 "held_in_off_hand"，原来不在表里，按「空栏位」算提升，
# 盗贼因此把加智力的 Beaded Orb 穿进了副手（盗贼副手应该是武器）
DUAL_WIELD = {"rogue"}
OFFHAND_TRINKET = ("holdable", "held_in_off_hand")


@functools.lru_cache(maxsize=4096)
def _info_cached(agent_n, item_id):
    from mcp import Agent
    r = Agent(agent_n).call("item_info", item=item_id)
    return r if isinstance(r, dict) and r.get("ok") else None


def info(agent, item_id):
    return _info_cached(agent.n, item_id)


# ---- 已绑定的物品（背包数据里没有绑定标记，自己记）：穿过的装备后绑定物品、交易被拒（cannot be traded）的物品 ----
import json as _json  # noqa: E402
import os as _os  # noqa: E402
_BOUND_FILE = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "bound_items.json")
_BOUND = globals().get("_BOUND")
if _BOUND is None:
    try:
        _BOUND = {k: set(v) for k, v in _json.load(open(_BOUND_FILE)).items()}
    except (OSError, ValueError):
        _BOUND = {}


def mark_bound(name, item_id):
    s = _BOUND.setdefault(name, set())
    if item_id in s:
        return
    s.add(item_id)
    try:
        _json.dump({k: sorted(v) for k, v in _BOUND.items()}, open(_BOUND_FILE, "w"))
    except OSError:
        pass


def is_bound(name, item_id, inf=None):
    global _BOUND_MT
    try:
        mt = _os.path.getmtime(_BOUND_FILE)
    except OSError:
        mt = None
    if mt and mt != globals().get("_BOUND_MT"):          # 文件被别处改过（人工补记）：合并进来
        _BOUND_MT = mt
        try:
            for k, v in _json.load(open(_BOUND_FILE)).items():
                _BOUND.setdefault(k, set()).update(v)
        except (OSError, ValueError):
            pass
    return (inf or {}).get("bind") == "on_pickup" or item_id in _BOUND.get(name, ())


# 小问题（第 30 轮）：标了「留给另一队、顺路寄」的装备：物品 id → (收件人, 到期时间)。
# 12:57 圣骑的 Worn Mail Vest 标了寄给 Linyeshtwo，12:58 又按 space 分给牧师，13:07 被牧师清包卖掉
_RESERVED = globals().get("_RESERVED")
if _RESERVED is None:
    _RESERVED = {}
RESERVE_S = 6 * 3600


def reserve(item_id, to):
    import time as _t
    _RESERVED[item_id] = (to, _t.time() + RESERVE_S)


def reserved(item_id):
    import time as _t
    v = _RESERVED.get(item_id)
    if v and v[1] > _t.time():
        return v[0]
    _RESERVED.pop(item_id, None)
    return None


def is_equipment(inf):
    return bool(inf) and inf.get("class") in ("armor", "weapon") and inf.get("slot") not in (
        None, "", "bag", "ammo", "non_equip", "shirt", "tabard")


def can_use(cls, level, inf):
    if not is_equipment(inf):
        return False
    if (inf.get("required_level") or 0) > level:
        return False
    if cls in DUAL_WIELD and inf.get("slot") in OFFHAND_TRINKET:
        return False                     # 盗贼副手放武器，不放副手物品
    allowed = inf.get("allowed_classes")
    if allowed and cls not in [c.lower() for c in allowed]:
        return False
    sub = inf.get("subclass_id")
    if inf["class"] == "armor":
        if sub == 4:
            return cls in ("warrior", "paladin") and level >= 40   # 板甲：40 级学会 Plate Mail 才能穿
        return sub in (0,) or sub in ARMOR.get(cls, {1})
    return sub in WEAPON.get(cls, set())


def score(cls, inf):
    """Rough value of an item for a class."""
    s = (inf.get("item_level") or 0) * 2 + (inf.get("armor") or 0) * 0.05
    stats = inf.get("stats") or {}
    if isinstance(stats, list):
        stats = {st.get("stat") or st.get("type"): st.get("value", 0) for st in stats}
    for k, v in stats.items():
        if k and any(w in str(k).lower() for w in WANTS.get(cls, ())):
            s += 3 * (v or 0)
    if inf.get("dps"):
        s += inf["dps"] * 3
    return s


def slots_for(inf):
    slot = inf.get("slot")
    return SLOT_GROUPS.get(slot, [slot])


CASTERS = {"mage", "priest", "warlock"}
BLUE = 3


def _dps(i):
    return (i or {}).get("dps") or 0


def caster_weapon_gain(agent, cls, equipment, inf):
    """Casters compare 'two-hander' vs 'main-hand + off-hand' as whole sets.
    Blue+ involved → full stat score; otherwise → plain weapon damage (DPS) gain."""
    worn = equipment.get("slots", {})
    mh = info(agent, worn["main_hand"]["id"]) if worn.get("main_hand") else None
    oh = info(agent, worn["off_hand"]["id"]) if worn.get("off_hand") else None
    blue = max((inf.get("quality_id") or 0), (mh or {}).get("quality_id") or 0,
               (oh or {}).get("quality_id") or 0) >= BLUE

    def val(i):
        return score(cls, i) if blue else _dps(i)
    cur = val(mh) + (0 if (mh or {}).get("slot") == "two_hand" else val(oh))
    slot = inf.get("slot")
    if slot == "two_hand":
        new = val(inf)                                   # replaces main + off hand
    elif slot in ("one_hand", "main_hand", "weapon"):
        keep_oh = 0 if (mh or {}).get("slot") == "two_hand" else val(oh)
        new = val(inf) + keep_oh
    elif slot in ("holdable", "off_hand"):
        if not blue:
            return 0                                     # off-hand trinkets add no damage
        base = 0 if (mh or {}).get("slot") == "two_hand" else val(mh)
        new = base + val(inf)
    else:
        return None
    return new - cur


ROGUE_MH_DAGGER = True   # 用户 2026-12-01：盗贼主手只用匕首，非匕首武器只比副手


SOON = 2   # 需求等级只高出 ≤2 级的装备也算「能装备」：先留给他，升级后 equip_upgrades 自动穿上


def upgrade_value(agent, cls, level, equipment, inf, lead=0):
    """>0 if inf is better than what's worn in its slot (or the slot is empty).
    lead: also count items whose required level is up to `lead` levels above `level`."""
    if not can_use(cls, level + lead, inf):
        return 0
    worn_mh = (equipment.get("slots") or {}).get("main_hand")
    if (inf.get("slot") in ("shield", "off_hand", "holdable") or "shield" in str(inf.get("slot"))) and worn_mh:
        mh = info(agent, worn_mh["id"]) or {}
        if mh.get("slot") == "two_hand":
            return 0
    if cls in CASTERS and inf.get("class") in ("weapon", "armor") and \
            inf.get("slot") in ("two_hand", "one_hand", "main_hand", "weapon", "holdable", "off_hand"):
        g = caster_weapon_gain(agent, cls, equipment, inf)
        if g is not None:
            return g
    worn = equipment.get("slots", {})
    best_gain = 0
    for s in slots_for(inf):
        cur = worn.get(s)
        if cls == "rogue" and ROGUE_MH_DAGGER and s == "main_hand" and inf.get("subclass_id") != 15:
            continue                                     # 用户 2026-12-01「盗贼主手换成匕首」：主手只放匕首（Ambush / 背刺要主手匕首）
        cur_score = score(cls, info(agent, cur["id"])) if cur and info(agent, cur["id"]) else 0
        best_gain = max(best_gain, score(cls, inf) - cur_score)
    # 盗贼双持（api 001925 起 equip 能带 slot）：单手 / 副手武器同时和主手、副手比，副手伤害打五折；
    # 副手里是法系副手物品（Beaded Orb 这类）时按空栏算
    if cls in DUAL_WIELD and inf.get("class") == "weapon" and inf.get("slot") in ("one_hand", "off_hand", "weapon") \
            and worn.get("main_hand"):
        oh = worn.get("off_hand")
        ohi = info(agent, oh["id"]) if oh else None
        oh_score = score(cls, ohi) if ohi and ohi.get("class") == "weapon" else 0
        best_gain = max(best_gain, (score(cls, inf) - oh_score) * 0.5)
    return best_gain


def equip_slot(agent, cls, equipment, inf):
    """api 001925：穿这件时该指定的部位。盗贼的单手武器不比主手好、但比副手好时放副手（"off_hand"）；
    其他情况返回 None（交给服务器按默认部位放）。"""
    if cls not in DUAL_WIELD or inf.get("class") != "weapon" or inf.get("slot") not in ("one_hand", "off_hand", "weapon"):
        return None
    if any(w in (inf.get("name") or "") for w in ("Skinning Knife", "Mining Pick", "Blacksmith Hammer", "Fishing Pole")):
        return None                                      # 专业工具不当武器
    if inf.get("slot") == "off_hand":
        return "off_hand"
    worn = equipment.get("slots", {}) or {}
    mh = worn.get("main_hand")
    if not mh:
        return None
    mhi = info(agent, mh["id"]) or {}
    if mhi.get("slot") == "two_hand":
        return None
    if cls == "rogue" and ROGUE_MH_DAGGER:
        if inf.get("subclass_id") == 15 and (mhi.get("subclass_id") != 15 or score(cls, inf) > score(cls, mhi)):
            return "main_hand"                           # 匕首：主手不是匕首、或比主手匕首好 → 放主手
        if inf.get("subclass_id") != 15:
            oh = worn.get("off_hand")
            ohi = info(agent, oh["id"]) if oh else None
            oh_score = score(cls, ohi) if ohi and ohi.get("class") == "weapon" else 0
            return "off_hand" if score(cls, inf) > oh_score else None
    if score(cls, inf) > score(cls, mhi):
        return None                                      # 比主手好：换主手
    oh = worn.get("off_hand")
    ohi = info(agent, oh["id"]) if oh else None
    oh_score = score(cls, ohi) if ohi and ohi.get("class") == "weapon" else 0
    return "off_hand" if score(cls, inf) > oh_score else None


def pick_recipient(members, inf):
    """members: list of dicts {agent, cls, level, equipment, free}. Returns the member to get it.

    Prefer someone who can use it as an upgrade, favouring the class whose primary armor
    type matches; otherwise the member with the most free bag slots.
    "fit" = can wear it now; "soon" = an upgrade once they gain ≤SOON levels (hold it for them).
    2026-11-19：Brackwater Boots（锁甲，需求 10 级）掉落时战士 9 级，被当成「没人能用」按背包空间给了法师，
    战士升到 10 级后也没再分配，绿装就这样丢了。"""
    cands = []
    for m in members:
        gain = upgrade_value(m["agent"], m["cls"], m["level"], m["equipment"], inf, lead=SOON)
        if gain > 0:
            primary = inf.get("class") == "armor" and inf.get("subclass_id") == PRIMARY_ARMOR.get(m["cls"])
            if inf.get("class") == "weapon" and inf.get("subclass_id") == 15:
                primary = m["cls"] == "rogue"            # 匕首优先给潜行者
            now = (inf.get("required_level") or 0) <= m["level"]
            cands.append((suits(m["cls"], inf), primary, now, gain, heavy_pref(m["cls"], inf), m))
    if cands:
        # 先看属性和护甲类型合不合这个职业（盗贼能穿布甲，但布甲给法系职业），再看现在能不能穿、主甲类型；
        # 战士和圣骑士都能用的重甲：没有法系属性给战士，带智力/精神给圣骑士；最后比提升多少
        cands.sort(key=lambda c: (c[0], c[2], c[1], c[4], c[3]), reverse=True)
        return cands[0][5], ("fit" if cands[0][2] else "soon")
    return max(members, key=lambda m: m["free"]), "space"


def heavy_pref(cls, inf):
    """板甲 / 锁甲在战士和圣骑士之间：带智力或精神（法系属性）优先圣骑士，否则优先战士（用户规则 2026-11-19）。"""
    if inf.get("class") != "armor" or inf.get("subclass_id") not in (3, 4) or cls not in ("warrior", "paladin"):
        return 0
    magic = bool(_stat_names(inf) & {"int", "spi"})
    return 1 if (cls == "paladin") == magic else 0


_STAT_KEY = {"strength": "str", "agility": "agi", "stamina": "sta", "intellect": "int", "spirit": "spi"}


def _stat_names(inf):
    stats = inf.get("stats") or {}
    if isinstance(stats, list):
        stats = {st.get("stat") or st.get("type"): st.get("value", 0) for st in stats}
    out = set()
    for k, v in stats.items():
        k = str(k).lower()
        if v and v > 0:
            out.add(_STAT_KEY.get(k, k[:3]))
    return out


def suits(cls, inf):
    """装备合不合这个职业的属性需求（用户规则：盗贼能穿布甲，但布甲没有盗贼要的属性，应该给法系职业）：
    - 比本职业主甲类型轻的护甲：要有本职业的主属性（不算耐力）才合适。
    - 其他带属性的：至少有一项是这个职业要的（WANTS）。不带属性的不限。"""
    st = _stat_names(inf)
    wants = WANTS.get(cls, set())
    lighter = inf.get("class") == "armor" and inf.get("subclass_id") in (1, 2, 3, 4) \
        and inf.get("slot") not in ("back", "finger", "neck", "trinket", "shield", "holdable", "off_hand_shield") \
        and inf.get("subclass_id") < PRIMARY_ARMOR.get(cls, 1)
    if lighter:
        # 比本职业主甲类型轻（盗贼穿布甲、战士穿皮甲）：要有本职业的主属性才算合适，耐力人人都要不算
        return bool(st & (wants - {"sta"}))
    if st:
        return bool(st & wants)
    return True
