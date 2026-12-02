"""survival 领域：呼吸 / 溺水 / 上岸 / 潜水开箱。从 tactics.py 搬来（docs/bot-domain-split.md 阶段 2），逻辑不变。
外部照旧用 T.breath_guard / T._breath_pct 访问（tactics.__getattr__ 转发到这里）。
规则的编号、说明和参数见同目录 rules.py。"""
import math
import time

from lib import dist, log  # noqa: F401
from domains._infra import log_every_t
from domains.world import zones as _ZN
from domains.survival import rules as _RULES
from domains.survival.rules import rule_param as _rp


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
DIVE_MAX_S = _rp("DIVE", "max_s")          # 单次潜水最长秒数（1.12 氧气 60 秒，留一半上浮）
DIVE_RESERVE_S = _rp("DIVE", "reserve_s")      # 剩余氧气少于这个就放弃、上浮
DIVE_REACH = _rp("DIVE", "reach")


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
                    if _ZN.p510_wet_pt(mp, x, y, h):       # P510：湖框内高度 <60 的是水面 / 浅水，不算岸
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


P809_HP = _rp("P809", "hp")        # P809：水里被怪打、血量低于这个百分比就先上岸再还手
P809_MAX_S = _rp("P809", "max_s")     # P809：同一次「游向岸」最多持续这么久，到点放弃（避免永远不还手）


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
        # P995：同一时刻只有一个上岸驱动，P809 不再另选浅滩（原来 z6–7 的「浅滩」仍在水下，和 P924 / 水面上岸互相改目标）
        if p995_steer(m, st, _breath_pct(st), f"水里被怪打（血 {round(st.get('hp_pct') or 0)}%）"):
            return True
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


P929_SWIM_YPS = _rp("P929", "swim_yps")     # P929：游速（码 / 秒）
P929_BREATH_S = _rp("P929", "breath_s")      # P929：呼吸总时长（秒）
P929_MARGIN_S = _rp("P929", "margin_s")      # P929：返岸预算余量（秒）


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
BREATH_TRUST = _RULES.enabled("BREATH_TRUST")
# 第 2 条：呼吸条消失（浮上水面）后这么多秒内仍在游泳，就贴着水面直线游向最近的岸，不交回别的逻辑（goto 过深水会沿水底走，又潜下去）
SURF_SHORE_S = _rp("SURF_SHORE", "window_s")
SURF_SHORE_LOCK_S = _rp("SURF_SHORE", "lock_s")  # 同一个岸点最多游这么多秒，没近 3 码就拉黑换点


def _surf_shore(m, p):
    """第 2 条：浮在水面上（没有呼吸条）、刚潜过水，贴着水面直线游向最近的岸点。接管返回 True。"""
    try:
        now = time.time()
        if now - (getattr(m, "_breath_seen_t", 0) or 0) > SURF_SHORE_S or not p:
            m._surf_tgt = None
            return False
        # P995：交给唯一的上岸驱动（岸点要高出真实水面；原来这里挑的 z6–7 点仍在水下，20 秒拉黑换点一轮接一轮）
        if p995_steer(m, dict(m.st or {}, swimming=True, pos=p), None, "刚潜过水、浮在水面"):
            return True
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


# ---------------- P995：唯一的上岸驱动 ----------------
# 12-02 10:52–11:24 Wetlands (-3150,-1252) 沼泽水道，a5（侏儒法师）30 分钟内溺水 2 次，a1/a2/a4 游了 30 多分钟。run.log 看到三件事：
# ①服务器让游泳的人停在水面下 2 码（z 恒 5.7，水面 ≈7.7）。人类 / 矮人在 5.7 没有呼吸条，侏儒个子矮（碰撞高度 ≈1 码），
#   在 5.7 头在水下，呼吸照掉；P433 往上游 z 不变（5.7→5.7，33 次），侏儒在这片水里只能靠上岸活命。
# ②_shore_pick 以自己的 z（5.7）为水面，「高出 0.5–5 码」挑到的 z6–7 点仍在水下（水面 7.7），岸点游到了还在水里，
#   「20 秒没近 3 码，拉黑换点」一轮接一轮。
# ③P924 锁定的岸点 move_to 返回 OK 但人不动：10:52:17–10:52:45 a5 离干地点恒 39 码、11:05:35–11:06:04 恒 12 码，
#   锁 31 秒到期时呼吸已 12–13%；同一时刻 _surf_shore / P809 / P510 / P924 / P504 / P376 各有自己的目标，每秒互相改写。
# 这里只保留一个目标（P995_HOLD_S 内别的规则不能改），岸点必须高出真实水面；导航 move_to 4 秒没进展就改服务器的
# 3D 直线游（目标点放到水面下，服务器不走导航网格，TrySwimMoveTo），再不行拉黑换点；失败 2 次后沿入水来路反向游回；
# 呼吸 <40% 只去最近的上岸点；仍失败时 unstuck，再不行（不在战斗中）读炉石。
P995_HOLD_S = 8.0          # 同一个目标至少锁这么久（期间只有到达 / 两段都没进展才换）
P995_STALL_S = 4.0         # 每段（导航 / 直线游）这么久没近 1 码就算没进展
P995_LAND_UP = 0.8         # 岸点地面至少高出水面这么多（0.3 时挑到 (-3130,-1219,z8.1)，正是 10:52 P924 锁了 31 秒没游到的那片水线）
P995_LAND_MAX_UP = 4.0     # 高出水面超过这么多当崖
P995_STEP_UP = 1.6         # 沿直线每 1.5 码地面升高不超过这么多（能走上去）


def p995_surface(m, p):
    """真实水面高度估计：本次游泳浮在水面时的最高 z + SWIM_DEPTH、学到的格子水面、登记湖框的水面，取最高。"""
    vals = []
    zm = getattr(m, "_p995_zmax", None)
    if zm is not None:
        vals.append(zm + _ZN.SWIM_DEPTH)
    try:
        ls = _ZN.learned_surface_z(getattr(m, "map", 0), (p["x"], p["y"]))
        if ls is not None:
            vals.append(ls)
        if _ZN._wet_box(getattr(m, "map", 0), (p["x"], p["y"])) is not None:
            vals.append(_ZN.wet_surface_z(getattr(m, "map", 0), (p["x"], p["y"])))
    except Exception:   # noqa: BLE001
        pass
    if not vals:
        vals.append(p.get("z", 0) + _ZN.SWIM_DEPTH)
    return max(vals)


def _p995_ground(nav, mp, x, y, near):
    hs = nav.find_heights(mp, x, y)
    if not hs:
        return None
    return min(hs, key=lambda h: abs(h - near))


P997_SPAWN_R = 60       # P997：岸点 / 撤退点这么近（码）数 classic.db 刷新点
P997_SPAWN_MAX = 4      # P997：刷新点（≥自己等级 -2）超过这么多个算「怪窝」，岸点优先挑稀的
P997_LOW_BREATH = 40    # P997：呼吸低于这个百分比时岸点只看最近，不查刷新点密度（保命优先）


def p997_wet_pt(map_id, pt):
    """P997：这个 (x, y) 是不是水里：在湖框内且 in_wet_water，或本地网格地面高度全部 < -1（海里 / 海底，如 (-2700,-872) 海底 z-38）。
    查不到高度返回 False（不当水点，不拦任何候选）。"""
    try:
        if _ZN.in_wet_water(map_id, (pt[0], pt[1])):
            return True
        from lib import _nav
        if _nav is None:
            return False
        hs = _nav.find_heights(map_id, pt[0], pt[1])
        return bool(hs) and max(hs) < -1.0
    except Exception:   # noqa: BLE001
        return False


def p997_spawn_n(m, pt):
    """P997：pt 周围 P997_SPAWN_R 码内、等级 ≥ 自己 -2 的敌对刷新点数（classic.db，按 10 码格缓存）；出错返回 0。"""
    try:
        import brain as _B
        return _B._hostile_density((m.st or {}).get("map", getattr(m, "map", 0)) or 0, (pt[0], pt[1]),
                                   P997_SPAWN_R, max(1, (getattr(m, "level", 1) or 1) - 2))
    except Exception:   # noqa: BLE001
        return 0


def _p995_land_pick(m, p, sz, ban):
    """离我最近、地面高出水面 P995_LAND_UP–P995_LAND_MAX_UP、沿直线一路能走上去的岸点。
    返回 (岸点 x, y, z, 直线游路点 x, y)：路点是这条直线上最后一个仍在水里（地面 ≤ 水面 - 1）的位置。找不到返回 None。
    P997：呼吸 ≥P997_LOW_BREATH% 时，刷新点 >P997_SPAWN_MAX 的岸点先跳过，继续找更远（≤45 码）的稀点；
    都是怪窝就退回刷新点最少的那个（降级，不拦上岸）。"""
    try:
        from lib import _nav
        if _nav is None:
            return None
        mp = (m.st or {}).get("map", getattr(m, "map", 0)) or 0
        _pc997 = _breath_pct(m.st or {})
        _chk997 = _pc997 is None or _pc997 >= P997_LOW_BREATH
        _dense997 = None                       # P997：最稀的怪窝岸点 (刷新点数, 岸点元组)
        for r in range(4, 46, 3):
            best = None
            for k in range(24):
                a = k * math.pi / 12
                x, y = p["x"] + r * math.cos(a), p["y"] + r * math.sin(a)
                if any(math.dist((x, y), b[:2]) < 6 for b in ban):
                    continue
                h = _p995_ground(_nav, mp, x, y, sz)
                if h is None or not (sz + P995_LAND_UP <= h <= sz + P995_LAND_MAX_UP):
                    continue
                if _ZN.p510_wet_pt(mp, x, y, h):
                    continue
                # 沿直线采样：地面每 1.5 码升高不超过 P995_STEP_UP；记下最后一个水里的点当直线游路点
                n = max(2, int(r / 1.5))
                prev, way, ok = None, None, True
                for i in range(1, n + 1):
                    sx, sy = p["x"] + (x - p["x"]) * i / n, p["y"] + (y - p["y"]) * i / n
                    g = _p995_ground(_nav, mp, sx, sy, prev if prev is not None else p.get("z", 0))
                    if g is None:
                        continue
                    if prev is not None and g - prev > P995_STEP_UP:
                        ok = False
                        break
                    if g > h + 1.5:            # 中间有比岸点高的坎
                        ok = False
                        break
                    if g <= sz - 1.0:
                        way = (sx, sy)
                    prev = g
                if ok:
                    cand = (x, y, h, way[0] if way else p["x"], way[1] if way else p["y"])
                    if _chk997:
                        n997 = p997_spawn_n(m, (x, y))
                        if n997 > P997_SPAWN_MAX:      # P997：怪窝岸点（a2 (-3223,-906) 100 码内 19 只 20+ 级 Murloc）先记下，继续找稀的
                            if _dense997 is None or n997 < _dense997[0]:
                                _dense997 = (n997, cand)
                            continue
                    best = cand
                    break
            if best:
                return best
        if _dense997:
            log_every_t(m, "p997land", 30, f"[P997] 45 码内的岸点 {P997_SPAWN_R} 码内刷新点都 >{P997_SPAWN_MAX}，"
                                           f"退回最稀的 ({round(_dense997[1][0])},{round(_dense997[1][1])})（{_dense997[0]} 个）")
            return _dense997[1]
        return None
    except Exception as ex:   # noqa: BLE001
        log_every_t(m, "p995pickerr", 300, f"[P995] 找岸点出错：{repr(ex)[:80]}")
        return None


def _p995_way(m, p, tgt, sz):
    """从我到 tgt 的直线上最后一个仍在水里（地面 ≤ 水面 - 1）的点，给直线游当路点；算不出返回 None。"""
    try:
        from lib import _nav
        if _nav is None:
            return None
        mp = (m.st or {}).get("map", getattr(m, "map", 0)) or 0
        r = math.dist((p["x"], p["y"]), tgt[:2])
        n = max(2, int(r / 1.5))
        way = None
        for i in range(1, n + 1):
            sx, sy = p["x"] + (tgt[0] - p["x"]) * i / n, p["y"] + (tgt[1] - p["y"]) * i / n
            g = _p995_ground(_nav, mp, sx, sy, sz)
            if g is not None and g <= sz - 1.0:
                way = (sx, sy)
        return way
    except Exception:   # noqa: BLE001
        return None


def _p995_new(m, p, sz, pct, why):
    """选一个新目标：呼吸 <40% 取最近的上岸点（岸点 / 入水点），失败 ≥2 次走入水来路，其余取最近岸点。"""
    ban = m.__dict__.setdefault("_p995_ban", [])
    fails = getattr(m, "_p995_fails", 0)
    trail = list(getattr(m, "_p995_trail", None) or [])
    entry = getattr(m, "_p995_entry", None)
    here = (p["x"], p["y"])
    land = _p995_land_pick(m, p, sz, ban)
    if pct is not None and pct < 40:
        opts = []
        if land:
            opts.append((math.dist(here, land[:2]), "land", land))
        if entry and not any(math.dist(entry[:2], b[:2]) < 3 for b in ban):
            opts.append((math.dist(here, entry[:2]), "entry", entry))
        if opts:
            d, kind, t = min(opts, key=lambda o: o[0])
            log(m.a, f"[P995] 呼吸 {round(pct)}%（<40%），停下其他行为，去最近的上岸点"
                     f"{'（入水点）' if kind == 'entry' else ''} ({round(t[0])},{round(t[1])},z{round(t[2])})，离我 {round(d)} 码")
            if kind == "land":
                return {"kind": "land", "tgt": land[:3], "way": land[3:5]}
            return {"kind": "trail", "pts": [], "tgt": entry[:3], "way": None}
    if entry and any(math.dist(entry[:2], b[:2]) < 3 for b in ban):
        entry = None                              # 入水点本身也失败过
    if fails >= 2 and (trail or entry):
        # 来路：游泳时一路记下的点（都游到过，按时间顺序）从最近的往回游（steer 每次取 pts[-1]），最后到入水前站的干地点
        pts = [t for t in trail if math.dist(here, t[:2]) > 3]
        tgt = entry[:3] if entry else (pts.pop(0)[:3] if pts else None)
        if tgt:
            log(m.a, f"[P995] 已有 {fails} 个上岸点失败，沿入水来路反向游回：{len(pts)} 个轨迹点 → 入水点 "
                     f"({round(tgt[0])},{round(tgt[1])},z{round(tgt[2])})，离我 {round(math.dist(here, tgt[:2]))} 码（{why}）")
            return {"kind": "trail", "pts": pts, "tgt": tgt, "way": None}
    if land:
        log(m.a, f"[P995] 锁定上岸点 ({round(land[0])},{round(land[1])},z{round(land[2])})（水面 z{round(sz, 1)}，"
                 f"岸高出水面 {round(land[2] - sz, 1)} 码），离我 {round(math.dist(here, land[:2]))} 码，"
                 f"{round(P995_HOLD_S)} 秒内不换（{why}）")
        return {"kind": "land", "tgt": land[:3], "way": land[3:5]}
    if entry:
        log(m.a, f"[P995] 附近找不到高出水面的岸点，游回入水点 ({round(entry[0])},{round(entry[1])},z{round(entry[2])})（{why}）")
        return {"kind": "trail", "pts": [t for t in trail if math.dist(here, t[:2]) > 3], "tgt": entry[:3], "way": None}
    return None


def _p995_escalate(m, st, pct):
    """失败太多：unstuck（自己 600 秒冷却），被拒且不在战斗中就读炉石（30 分钟最多一次）。返回 True 表示发了动作。"""
    now = time.time()
    if now - getattr(m, "_p981_us", 0) > 600:
        m._p981_us = now
        r = m.a.call("unstuck")
        log(m.a, f"[P995] 上岸连续失败 {getattr(m, '_p995_fails', 0)} 次，unstuck：{str(r)[:80]}")
        if not (isinstance(r, dict) and r.get("error")) and "ERR" not in str(r)[:8]:
            return True
    if not st.get("combat") and not st.get("attacker_details") and now - getattr(m, "_p840_hs", 0) > 1800:
        m._p840_hs = now
        r = m.a.call("use_item", item="Hearthstone")
        log(m.a, f"[P995] unstuck 不可用，不在战斗中，读炉石脱困（呼吸 {'-' if pct is None else round(pct)}%）：{str(r)[:80]}")
        time.sleep(11)
        return True
    return False


def p995_track(m, st, p):
    """游泳时每次调用：记入水来路轨迹、浮在水面时的 z（水面估计）和学到的水面格子。"""
    try:
        if not getattr(m, "_p995_entry", None) and getattr(m, "_last_dry", None):
            m._p995_entry = m._last_dry
        tr = getattr(m, "_p995_trail", None)
        if tr is None:                           # p995_reset 上岸时置成 None
            tr = m._p995_trail = []
        if not tr or math.dist(tr[-1][:2], (p["x"], p["y"])) >= 3:
            tr.append((p["x"], p["y"], p["z"]))
            del tr[:-40]
        from lib import _nav
        if _nav is not None:
            mp = (m.st or {}).get("map", getattr(m, "map", 0)) or 0
            g = _p995_ground(_nav, mp, p["x"], p["y"], p["z"])
            if g is not None and g < p["z"] - 0.5:           # 浮在水里（不是踩着底涉水）才算游泳高度
                zm = getattr(m, "_p995_zmax", None)
                if zm is None or p["z"] > zm + 0.2:
                    m._p995_zmax_t = time.time()        # 第一次到这个高度的时间：在这里浮够 3 秒才算「游泳高度」
                if zm is None or p["z"] > zm:
                    m._p995_zmax = p["z"]
                if p["z"] >= (m._p995_zmax - 0.2):
                    _ZN.note_swim(mp, p["x"], p["y"], p["z"])
    except Exception as ex:   # noqa: BLE001
        log_every_t(m, "p995trkerr", 300, f"[P995] 记轨迹出错：{repr(ex)[:80]}")


def p995_reset(m):
    for k in ("_p995", "_p995_trail", "_p995_entry", "_p995_zmax", "_p995_zmax_t"):
        m.__dict__[k] = None
    m._p995_ban = []
    m._p995_fails = 0


def p995_active(m):
    s = getattr(m, "_p995", None)
    return bool(s) and time.time() - s.get("t0", 0) < 120


def p995_steer(m, st, pct=None, why=""):
    """唯一的上岸驱动：有锁定目标就继续推它，没有就选一个。返回 True 表示这一 tick 用来上岸。
    多个线程（自己的 tick、队长的赶路循环）同时调用时，只有拿到锁的那个发指令，其余直接返回 True（不另发指令）。"""
    import threading
    mx = m.__dict__.setdefault("_p995_mx", threading.Lock())
    if not mx.acquire(blocking=False):
        return True
    try:
        p = (st or {}).get("pos") or {}
        if not p or not st.get("swimming"):
            return False
        now = time.time()
        sz = p995_surface(m, p)
        s = getattr(m, "_p995", None)
        if s and now - s["t0"] > 120:            # 兜底：一个目标最多 2 分钟
            s = m._p995 = None
        if s is None:
            s = _p995_new(m, p, sz, pct, why)
            if not s:
                log_every_t(m, "p995none", 20, f"[P995] 找不到上岸点也没有入水点（水面 z{round(sz, 1)}），交回旧逻辑")
                return False
            s.update(t0=now, seg_t=now, stage="nav", best=None, low40=pct is not None and pct < 40)
            m._p995 = s
        # 呼吸刚跌破 40%：当前目标比最近的上岸点远 8 码以上就换一次
        if pct is not None and pct < 40 and not s.get("low40"):
            s["low40"] = True
            m._p995 = None
            s2 = _p995_new(m, p, sz, pct, why)
            if s2:
                s2.update(t0=now, seg_t=now, stage="nav", best=None, low40=True)
                if math.dist((p["x"], p["y"]), s2["tgt"][:2]) + 8 < math.dist((p["x"], p["y"]), s["tgt"][:2]):
                    s = s2
            m._p995 = s
        here = (p["x"], p["y"])
        # 当前要去的点：轨迹模式先走轨迹点，最后到入水点；岸点模式直线游阶段先到路点
        if s["kind"] == "trail" and s.get("pts"):
            goal = s["pts"][-1]
            if math.dist(here, goal[:2]) < 2.5:
                s["pts"].pop()
                s["seg_t"], s["best"] = now, None
                goal = s["pts"][-1] if s["pts"] else s["tgt"]
        else:
            goal = s["tgt"]
        d = math.dist(here, goal[:2])
        if s["best"] is None or d < s["best"] - 1.0:
            s["best"], s["best_t"] = d, now
        # 到了岸点平面位置还在游泳：这个点不是岸
        if goal is s["tgt"] and d < 2.0:
            s["best_t"] = now - P995_STALL_S - 1
            s["stage"] = "swim"
        if now - s.get("best_t", now) > P995_STALL_S and now - s["t0"] >= P995_STALL_S:
            if s["stage"] == "nav":
                s["stage"], s["best"], s["best_t"] = "swim", d, now
                log(m.a, f"[P995] 导航 move_to {round(P995_STALL_S)} 秒没近 1 码（离目标 {round(d)} 码），改服务器 3D 直线游")
            elif now - s["t0"] >= P995_HOLD_S:
                ban = m.__dict__.setdefault("_p995_ban", [])
                ban.append(tuple(s["tgt"][:3]))
                del ban[:-8]
                m._p995_fails = getattr(m, "_p995_fails", 0) + 1
                log(m.a, f"[P995] 目标 ({round(s['tgt'][0])},{round(s['tgt'][1])}) 导航和直线游都没进展（{round(now - s['t0'])} 秒，"
                         f"离 {round(d)} 码），拉黑，第 {m._p995_fails} 次失败（呼吸 {'-' if pct is None else round(pct)}%）")
                m._p995 = None
                if m._p995_fails >= 4 or (pct is not None and pct < 20 and m._p995_fails >= 2):
                    if _p995_escalate(m, st, pct):
                        return True
                return True
        try:
            m.a.call("stop_follow")
        except Exception:   # noqa: BLE001
            pass
        swim_z = sz - _ZN.SWIM_DEPTH - 0.6        # 低于游泳高度：服务器判「水下目标」，走 3D 直线，不走导航网格
        if s["stage"] == "swim" and not s.get("way") and not s.get("way_done"):
            s["way"], s["way_done"] = _p995_way(m, p, s["tgt"], sz), True    # 入水点 / 轨迹终点没有预先算路点
        if s["kind"] == "trail" and goal is not s["tgt"]:
            r = m.a.call("move_to", x=goal[0], y=goal[1], z=min(goal[2], swim_z))
        elif s["stage"] == "swim" and s.get("way") and math.dist(here, s["way"]) > 2.0:
            r = m.a.call("move_to", x=s["way"][0], y=s["way"][1], z=swim_z)
        else:
            r = m.a.call("move_to", x=goal[0], y=goal[1], z=goal[2] + 0.5)
        log_every_t(m, "p995mv", 5, f"[P995] 上岸中：{s['kind']}/{s['stage']} 离目标 {round(d)} 码，z={round(p.get('z', 0), 1)} "
                                    f"水面 z{round(sz, 1)} 呼吸 {'-' if pct is None else round(pct)}%，move_to：{str(r)[:40]}")
        time.sleep(1.0)
        return True
    except Exception as ex:   # noqa: BLE001
        log_every_t(m, "p995err", 300, f"[P995] 上岸驱动出错：{repr(ex)[:80]}")
        return False
    finally:
        mx.release()


P924_NONE_S = _rp("P924", "none_s")        # P924：呼吸值连续这么多秒都是 None（头在水面上）才把 P433 上浮计数清零
P924_LOCK_S = _rp("P924", "lock_s")        # P924：锁定的上岸点最多游这么多秒，没上岸就解锁换路（解锁后同样时长内不再锁）


P998_HP = 50          # P998：水里被怪打、血低于这个百分比时先放自保
P998_BREATH_MIN = 30  # P998：呼吸低于这个百分比（或快溺水）时上岸优先，不放自保


def p998_selfsave(m, st, pct):
    """P998：a2 11:38:30–11:39:00 在水面上岸时被怪打，血 97→0、药水 4 瓶没用：上岸驱动（_surf_shore / p995_steer）每 tick 返回 True，
    brain 里的药水 / 治疗 / 撤退分支都轮不到。游泳中有攻击者、hp<P998_HP%、呼吸 ≥P998_BREATH_MIN%（或没有呼吸条）时，
    先放一次瞬发自保（Renew / 盾 / 脱离技能 / 药水，复用 P651 的 _p651_walk_selfsave，间隔 P651_EVERY_S 秒），不阻止上岸，
    不改任何行走目标；出错只记日志。"""
    try:
        if not st.get("swimming") or not st.get("attacker_details"):
            return False
        hp = st.get("hp_pct")
        if hp is None or not (0 < hp < P998_HP) or (pct is not None and pct < P998_BREATH_MIN):
            return False
        import brain as _B
        a = m.a
        a._last_status = st                       # _p651_walk_selfsave 读 a._last_status
        t0 = getattr(a, "_p651_t", 0)
        _B._p651_walk_selfsave(a, force=True)
        if getattr(a, "_p651_t", 0) != t0:
            log_every_t(m, "p998", 10, f"[P998] 水里被怪打 hp {round(hp)}% 呼吸 {'-' if pct is None else round(pct)}%，先放自保再继续上岸")
            return True
    except Exception as ex:   # noqa: BLE001
        log_every_t(m, "p998err", 300, f"[P998] 水里自保出错：{repr(ex)[:80]}")
    return False


def breath_guard(m, st):
    """Remember the last dry spot; if we're under water and running out of breath, go back there.
    Returns True if it took over this tick."""
    p = st.get("pos") or {}
    if not st.get("swimming"):
        # P510：湖框内 z<60 的「不在游泳」位置是浅水 / 水面（10:46 回干点 z≈54–55 全是水），不记成干地点
        if p and not _ZN.p510_wet_pt(getattr(m, "map", 0), p["x"], p["y"], p["z"]):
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
        if getattr(m, "_p995", None):
            log(m.a, f"[P995] 已上岸（{round(time.time() - m._p995.get('t0', time.time()))} 秒，"
                     f"失败 {getattr(m, '_p995_fails', 0)} 次），清掉上岸目标")
        if getattr(m, "_p995_trail", None) or getattr(m, "_p995", None):
            p995_reset(m)
        return False
    pct = _breath_pct(st)
    if p:
        p995_track(m, st, p)                     # P995：入水来路轨迹 + 水面高度
    p998_selfsave(m, st, pct)                    # P998：上岸驱动会接管整个 tick，先放自保再游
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
                            or (_tot_s >= 20 and _ZN.in_wet_nogo(getattr(m, "map", 0), (p["x"], p["y"])))):   # P394；P501：40 → 20（02:45 全队 17 秒内致死）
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
        # P995：已在游泳高度（本次游泳浮着时的最高 z）就不再往上游：服务器把游泳的人放在水面下 2 码，再上浮 z 也不变
        # （a5 侏儒 33 次 5.7→5.7），白白耗掉 3–6 秒呼吸，直接交给下面的 P995 上岸
        _zm995 = getattr(m, "_p995_zmax", None)
        if m._p433_n <= 4 and _zm995 is not None and p.get("z", 0) >= _zm995 - 0.3 \
                and time.time() - (getattr(m, "_p995_zmax_t", None) or time.time()) >= 3:
            log_every_t(m, "p995noup", 10, f"[P995] 呼吸 {round(pct)}%，z={round(p.get('z', 0), 1)} 已是游泳高度（水面下 "
                                           f"{_ZN.SWIM_DEPTH} 码），上浮没用，直接上岸")
            m._p433_n = 99
        if m._p433_n <= 4:
            log_every_t(m, "p433up", 5, f"[P433] 呼吸只剩 {round(pct)}%，先垂直上浮到水面（第 {m._p433_n} 次）")
            m.a.call("move_to", x=p["x"], y=p["y"], z=p["z"] + 30)
            time.sleep(1.2)
            return True
    # P995：从这里起只有一个上岸驱动（P924 / P981 / P955 / P840 / P504 / P376 / P754 / P510 只在它找不到任何目标时才跑）
    if p and p995_steer(m, st, pct, why):
        return True
    if pct is not None and p:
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
        if _dry504 and _ZN.p510_wet_pt(getattr(m, "map", 0), _dry504[0], _dry504[1], _dry504[2]):
            _ok510 = [h for h in (getattr(m, "_dry_hist", None) or [])
                      if not _ZN.p510_wet_pt(getattr(m, "map", 0), h[0], h[1], h[2])]
            _dry504 = min(_ok510, key=lambda h: math.dist(h[:2], (p["x"], p["y"]))) if _ok510 else None
            log_every_t(m, "p510dry", 10, f"[P510] 回干点在湖框水面（z<{_ZN.LAKE_LAND_Z}），"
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
        _sub611 = _ZN.in_wet_nogo(getattr(m, "map", 0), (p["x"], p["y"])) \
            and p.get("z", 99) < _ZN.wet_surface_z(getattr(m, "map", 0), (p["x"], p["y"])) - 2.0
        if not st.get("swimming") and not _sub611:
            return False
        if _sub611 and not st.get("swimming"):
            log_every_t(m, "p611sub", 10, f"[P611] 湖框内 z={round(p['z'], 1)}（水面下）但服务器没标游泳，不开锁 / 制作 / 绷带，先上岸")
        _t0 = getattr(m, "_swim_tot0", None)
        _long = bool(_t0) and time.time() - _t0[0] >= 20
        # shortcut: 只在湖框内生效（别处渡水赶路不拦），其它水域有需要再放开
        # P995：没登记湖框、但游过时记下了水面的水域（learned_surface_z）也算，游泳 ≥20 秒就先上岸
        _lw995 = _ZN.learned_surface_z(getattr(m, "map", 0), (p["x"], p["y"])) is not None and st.get("swimming")
        _box510 = _ZN.in_wet_nogo(getattr(m, "map", 0), (p["x"], p["y"]))
        if not (_box510 or _lw995) \
                or not (_long or (_box510 and p["z"] < _ZN.wet_land_z(getattr(m, "map", 0), (p["x"], p["y"])))):
            return False
        if p995_steer(m, st, _breath_pct(st), f"游泳 {round(time.time() - _t0[0]) if _t0 else 0} 秒，不协助 / 拉怪 / 拾取"):
            return True
        _sp = _shore_pick(m, p, [])
        if not _sp:
            # P754：附近没有能爬上去的岸点（崖点被拒）时，游回入水点（真陆地）而不是放行去协助 / 拉怪
            _d754 = getattr(m, "_last_dry", None)
            if _d754 and not _ZN.p510_wet_pt(getattr(m, "map", 0), _d754[0], _d754[1], _d754[2]) \
                    and math.dist((_d754[0], _d754[1]), (p["x"], p["y"])) < 250:
                log_every_t(m, "p754ash", 10, f"[P754] 附近没有能爬上去的岸点，游回入水点 ({round(_d754[0])},{round(_d754[1])},z{round(_d754[2])})")
                m.a.call("move_to", x=_d754[0], y=_d754[1], z=_d754[2] + 1)
                time.sleep(1.0)
                return True
            return False
        # P754：已有 ≥2 个浅滩点失败（breath_guard 拉黑）时，P510 上岸也改游回入水点，不再朝同一个崖点游
        _d754b = getattr(m, "_last_dry", None)
        if len(getattr(m, "_shore_ban", None) or []) >= 2 and _d754b \
                and not _ZN.p510_wet_pt(getattr(m, "map", 0), _d754b[0], _d754b[1], _d754b[2]) \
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
