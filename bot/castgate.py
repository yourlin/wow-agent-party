"""Pre-cast checks (用户 2026-11-21「使用前要判断是否满足条件，不要一直使用失败」).

Every Member.cast goes through brain._cast_wait, which asks check() first. When a condition is
known to fail, the cast is skipped locally (no API call) and the caller simply tries something
else next tick. Server failure events feed back into the same state (on_event), so a condition we
could not see up front (no reagents, stunned, mounted) blocks the spell instead of being retried.

Checked before casting:
  dead / ghost, on a flight path, still casting (cast bar), global cooldown, the spell's own
  cooldown (spellbook cooldown_ms), not enough mana / rage / energy, blocked after a server event
  (no reagents 10 min, stunned / disarmed / feared 2 s, mounted 5 s).
"""
import collections
import time

# spells that don't trigger / respect the global cooldown in 1.12
OFF_GCD = {"Bloodrage", "Heroic Strike", "Counterspell", "Evasion", "Sprint", "Berserker Rage",
           "Lay on Hands", "Divine Protection", "Blessing of Protection", "Fade"}

_ST = globals().get("_ST") or {"skips": collections.defaultdict(collections.Counter), "log_t": {}}

# 用户 2026-11-21「圣骑士抗怪的时候，不释放治疗技能」：坦克读条治疗时不出手、不拉仇恨，怪会转去打别人。
# 定位是坦克、身边 10 码内有怪在打他时，这几个治疗一律不发（给队友和给自己都不发）
TANK_NO_HEAL = {"Holy Light", "Flash of Light", "Lay on Hands", "Healing Wave", "Lesser Healing Wave",
                "Healing Touch", "Regrowth", "Rejuvenation"}


def _tanking(m, st):
    party = m.__dict__.get("_party")
    if party is None or len(getattr(party, "members", ()) or ()) < 2:
        return False                    # 单刷没有坦克一说，自己奶自己照旧
    try:
        import rolectl as RC
        if RC.ensure_roles(party).get(m.name) != "tank":
            return False
    except Exception:   # noqa: BLE001
        return False
    return bool(st.get("combat")) and any((a.get("distance") or 99) <= 10 for a in st.get("attacker_details") or [])


def _book_spell(m, name):
    try:
        return m.spell(name) or {}
    except Exception:   # noqa: BLE001
        return {}


def check(m, name, target=None):
    """Reason string when the cast would certainly fail, else None."""
    now = time.time()
    st = m.__dict__.get("st") or {}
    life = (st.get("life") or {}).get("state", "alive")
    if life != "alive":
        return "不是活着的状态"
    if st.get("flying"):
        return "在飞行路线上"
    if m.__dict__.get("_cast_busy", 0) > now:
        return "正在读条"
    blk = m.__dict__.get("_gate_all", (0, ""))
    if blk[0] > now:
        return blk[1]
    sb = m.__dict__.get("_gate_spell", {}).get(name)
    if sb and sb[0] > now:
        return sb[1]
    if name not in OFF_GCD and m.__dict__.get("_gcd_until", 0) > now:
        return "公共冷却"
    if m.__dict__.get("_spell_ready", {}).get(name, 0) > now:
        return "冷却中"
    if name in TANK_NO_HEAL and _tanking(m, st):
        return "抗怪中不放治疗"
    sp = _book_spell(m, name)
    if not sp:
        return None                     # not a spellbook spell (e.g. a profession): don't guess
    pw = st.get("power") or {}
    cost = sp.get("cost") or 0
    if cost and (sp.get("power") in (None, pw.get("type"))):
        scale = 10 if pw.get("type") == "rage" else 1
        if cost / scale > (pw.get("cur") or 0):
            return {"rage": "怒气不够", "energy": "能量不够"}.get(pw.get("type"), "法力不够")
    return None


def skipped(m, name, why):
    """Count a skipped cast; one summary line per character every 10 minutes."""
    c = _ST["skips"][m.name]
    c[(name, why)] += 1
    now = time.time()
    if now - _ST["log_t"].get(m.name, 0) >= 600 and c:
        _ST["log_t"][m.name] = now
        top = "，".join(f"{n}（{w}）×{k}" for (n, w), k in c.most_common(6))
        try:
            from lib import log
            log(m.a, f"[施法预检] 10 分钟内条件不满足、没有发出的施法：{top}")
        except Exception:   # noqa: BLE001
            pass
        c.clear()


def on_success(m, name):
    now = time.time()
    sp = _book_spell(m, name)
    cdms = sp.get("cooldown_ms") or 0
    if cdms:
        m.__dict__.setdefault("_spell_ready", {})[name] = now + cdms / 1000
    if name not in OFF_GCD:
        energy = ((m.__dict__.get("st") or {}).get("power") or {}).get("type") == "energy"
        m._gcd_until = now + (1.0 if energy else 1.5)


def on_event(m, e):
    """Server-side 'cast failed: <spell> (...)' event → block what we now know won't work."""
    now = time.time()
    body = e[len("cast failed: "):]
    sk = body.split(" (")[0]
    why = body[len(sk):].strip()
    gs = m.__dict__.setdefault("_gate_spell", {})
    if "(cooldown)" in why:
        sp = _book_spell(m, sk)
        cdms = sp.get("cooldown_ms") or 0
        m._gcd_until = max(m.__dict__.get("_gcd_until", 0), now + 1.5)
        if cdms:
            m.__dict__.setdefault("_spell_ready", {})[sk] = now + cdms / 1000
    elif "code 92 " in why or "REAGENTS" in why:
        gs[sk] = (now + 600, "缺材料（10 分钟内不再试）")
    elif "code 141 " in why or "disarmed" in why or "stunned" in why.lower():
        # P195：14:24 / 14:37 复活后几秒内施法返回 code 141（复活虚弱 / 状态没同步），2 秒闸门挡不住一秒十几次；
        # 刚复活（_post_res）时拦 10 秒，战斗中被眩晕仍是 2 秒
        _gate_s = 10 if getattr(m, "_post_res", False) else 2
        m._gate_all = (now + _gate_s, "被控制 / 缴械" if _gate_s == 2 else "刚复活施法被拒（code 141）")
    elif "code 57 " in why:
        m._gate_all = (now + 5, "在坐骑上")
    elif "code 19 " in why:
        m._gate_all = (now + 5, "已死亡")
