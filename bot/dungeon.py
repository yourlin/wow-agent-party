"""打副本（用户 2026-11-24「Atlas：规划副本」）。由 bot/orders.json 的 {"do":"dungeon","id":"TheDeadmines"} 步骤驱动，
资料在 guide/data/dungeons.json（Atlas 的首领顺序 + classic.db 坐标）。每个队长 tick 调一次 tick()：

  1. 不在副本地图：全队去入口（能飞 / 炉石就用），到了每人 enter_dungeon；
  2. 在副本里：附近（TRASH_R 码内）有活着的敌对怪先打；否则去下一个没打的首领点，
     首领在就打，到点上看不到活的就算打过了（死了或别人打了）；物体步骤（火药桶）就 use_object，再用 then 写的物体（炮）；
  3. 必打的首领都打过：全队炉石出副本，这一步完成。
进度写在指令步骤里（killed），重启后接着打。副本里精英怪不算「高级/稀有怪」（brain._rare_mob 看 in_dungeon），
否则队员不协助、看见就撤。
"""
import json
import math
import os
import threading
import time

from lib import dist, goto, log

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "guide", "data", "dungeons.json")
TRASH_R = 35          # 码：这么近的活敌对怪先清
AT_BOSS_R = 25        # 码：走到首领点这么近、看不到活的首领就算打过了
_INSIDE = {"map": None, "names": set(), "t": 0.0}
# 用户 2026-11-24「副本内的小队战术设计有没有？」——副本里的战术（野外的规则偏「躲」，副本里要「控节奏」）：
REST_HP = 70          # 开下一波前：活着的人血都 ≥ 这么多 %
REST_MANA = 50        # 治疗 / 法系蓝都 ≥ 这么多 %
REST_MAX_S = 60       # 最多等这么久（喝水吃东西由各自的回血逻辑做）
DNG_DUR_MIN = 0.5     # P581：去入口前最低耐久（原 80%，低于这个先去修）
DNG_HPMP_MIN = 60     # P581：去入口前血蓝 %（原 90%，离入口 250 码外才查，路上会回）
PULL_R = 45           # 码：只拉这么近的一组；更远的等走过去再说
# 用户 2026-11-26「打副本需要先看攻略，按照攻略组织队伍」。死亡矿井攻略要点（整理自 Wowhead / Icy Veins / Wowpedia /
# wowcalc 的经典版攻略摘要）：1 坦克 + 1 专职治疗 + 3 输出，最好 19 级以上；在 Moonbrook 矿井入口集合后再进；
# 去入口路上有怪要成队走；治疗省蓝，上船前停下喝水；门前打死精英后身后会来 2–3 个施法怪
GUIDE = {"TheDeadmines": {
    "party": "坦克 Linyeshtwo（战士），专职治疗 Linyeshfour（牧师），输出 Linyeshone（圣骑士，兼副坦 / 副治疗）、"
             "Linyeshthree（盗贼，闷棍人形怪）、Linyeshfive（法师，变羊控场）",
    "need": {"坦克": ("warrior", "paladin"), "治疗": ("priest", "paladin")},
    "notes": ["入口外 Moonbrook 先清营再成队走到入口", "入口集合、回满血蓝再进",
              "一次只拉一组，治疗蓝 50% 以下停下喝水", "门前打死精英后注意身后来的 2–3 个施法怪",
              "上船（Mr. Smite 之后）前全队喝满"]}}
ENTRY_GATHER_R = 30   # 码：进本前活着的人都要在入口这么近内
# 用户 2026-11-26「入口路上那个 Henchman 点先清掉再进」：去入口必经的精英营（圆心, 半径）
CLEAR_SPOTS = {"TheDeadmines": [((-11115, 1485), 50)]}
CLEAR_STAGE = 40      # 码：在营外这么远集合
CLEAR_FRESH_S = 240   # 清完这么久内直接去入口（怪约 5 分钟重生）
CLEAR_MAX_S = 1200    # 一趟清路最多这么久
CLEAR_BLOCK_WAIT_S = 300   # P941：路上剩下的怪全拉不了时，在营外最多等这么久再推迟
P960_START_R = 250    # P960 重开：离入口 ≤ 这么近才起跑（直线 250 码；P974：真实路程 495–836 码，7 码/秒需 70–120 秒，_dng_dash 有效期因此改 180 秒）
P960_STAGE_S = 45     # P960 重开：起跑前等队员最多这么久，到点必走
DASH_R = 350          # 用户 2026-12-01：confirmed 步骤离入口这么近就不清营，直接冲进入口
CAMP_SAFE_LO = 27     # P941：队伍最低等级到这个数（Highwayman 18 +9）不再推迟
# P1022：用户 2026-12-02 16:5x「改成在警戒范围外逐个拉怪清出通道」：这些副本的入口营不再冲（P960 / P965 关掉），
# 一律走 _clear_path：停在警戒范围外，一次拉一只集火，清完路线再走到入口进本。超时 / 拉不了也不走进营，留在营外继续清
CLEAR_MODE = {"TheDeadmines"}
P1022_NEIGHBOR_R = 12    # 码：目标这么近内另有活怪就算会连带（社交仇恨范围），先拉别的
P1022_NEIGHBOR_MAX = 1   # 目标 P1022_NEIGHBOR_R 码内最多再有这么多只（精英则不能再有别的精英）
P1022_STEP = 35          # 码：清营模式下路上没看到怪时，每次只往前走这么远再重新 look
P1022_EMERG_R = 80       # 码：清营模式下离入口这么近被围才允许 P965 冲入口（进本即脱战）
PATH_STEP = 10        # 码：路线点间距
PATH_MARGIN = 5       # 码：警戒范围再加这么多压到路线上才算挡路
STOP_EXTRA = 10       # 码：停在警戒范围外这么远
JOIN_R = 60           # 码：去入口前活着的队员都要在队长这么近内
JOIN_MAX_S = 180      # 每次最多等这么久，过了照样走（队员按自己的追队逻辑跟上）
P947_JOIN_HARD_S = 480   # P947：入口营附近有人 >100 码时最多等这么久（到点照样走，保证有进展）
_JOIN = globals().get("_JOIN") or {}
_STALL = globals().get("_STALL") or {}   # P933：入口 → {t0, p, n}，连续发令但没挪动的计数（热更新保留）
# 首领打法（Atlas 首领说明 + 1.12 机制）：开打前喊出来写日志，打的时候按这里调整
BOSS_NOTES = {
    "Rhahk'Zor": "单体近战，坦克拉住，全力输出",
    "Sneed's Shredder": "伐木机死后会掉出 Sneed，继续打 Sneed，别急着走",
    "Gilnid": "周围有很多 Goblin 小怪，先清两边的小怪再拉首领",
    "Mr. Smite": "血量 66% / 33% 时会眩晕全队并换武器，治疗提前给坦克套盾 / 恢复",
    "Captain Greenskin": "带 2 个 Defias Pirate，法师变羊一个，先杀小怪",
    "Edwin VanCleef": "血量 50% 叫出 2 个 Defias Blackguard，先杀小怪再打他；坦克别让他打治疗",
    "Cookie": "可选，会吃东西回血，有打断就打断",
}
_REST = {}         # 开下一波前等回满：开始等的时间（指令步骤每 tick 从文件重读，不能存在 step 里）


def _rested(party):
    """全队状态够开下一波：没人在战斗、活着的人血和蓝都够。返回 (ok, 原因)。"""
    for x in party.members:
        s = x.st or {}
        if (s.get("life") or {}).get("state", "alive") != "alive":
            return False, f"{x.name} 还没复活"
        if s.get("combat"):
            return False, f"{x.name} 在战斗"
        if (s.get("hp_pct") or 100) < REST_HP:
            return False, f"{x.name} 血 {s.get('hp_pct')}%"
        pw = s.get("power") or {}
        if pw.get("type") == "mana" and x.cls in ("priest", "mage", "paladin") and (pw.get("pct") or 100) < REST_MANA:
            return False, f"{x.name} 蓝 {pw.get('pct')}%"
    return True, ""


def data(did):
    try:
        return json.load(open(DATA, encoding="utf-8")).get(did)
    except (OSError, ValueError):
        return None


def inside_names(map_id):
    """副本地图上所有怪的名字（brain._rare_mob 用：副本里这些精英不当高级/稀有怪）。"""
    if _INSIDE["map"] != map_id:
        import sqlite3
        names = set()
        try:
            db = sqlite3.connect(f"file:{os.path.join(HERE, '..', 'data', 'classic.db')}?mode=ro", uri=True)
            names = {r[0] for r in db.execute("SELECT DISTINCT t.Name FROM creature c JOIN creature_template t "
                                              "ON t.Entry = c.id WHERE c.map = ?", (map_id,))}
            db.close()
        except Exception:   # noqa: BLE001
            pass
        _INSIDE.update(map=map_id, names=names)
    return _INSIDE["names"]


def in_dungeon(name):
    """name 是当前所在副本里的怪，且最近 60 秒有人在副本里。"""
    return time.time() - _INSIDE["t"] < 60 and name in _INSIDE["names"]


def _pos(p):
    return (p["x"], p["y"], p.get("z", 0))


def _clear_spots(m, party, d, step, save):
    """用户 2026-11-26「入口路上那个 Henchman 点先清掉再进」：去入口的路上有精英营（CLEAR_SPOTS），
    先全队在营外 CLEAR_STAGE 码集合，回满血蓝，一只一只拉（hunt 自带「拉了会带出一群就不拉」的判断）把营里清掉，
    清完马上去入口（怪约 5 分钟重生）。每个点最多清 CLEAR_MAX_S 秒，过了照样走。返回 True 表示这个 tick 用掉了。"""
    import brain as B
    import tactics as T
    now = time.time()
    for c, r in CLEAR_SPOTS.get(step.get("id"), []):
        key = f"{round(c[0])},{round(c[1])}"
        cl = step.setdefault("cleared", {})
        if now - cl.get(key, 0) < CLEAR_FRESH_S:
            continue                                   # 刚清过：直接去入口
        t0 = step.setdefault("clear_t0", {}).setdefault(key, now)
        if now - t0 > CLEAR_MAX_S:
            continue                                   # 清太久了：照样走
        if dist(m.pos, c) > r + CLEAR_STAGE + 30:
            v = (m.pos[0] - c[0], m.pos[1] - c[1])
            n = max(1.0, math.hypot(*v))
            stage = (c[0] + v[0] / n * (r + CLEAR_STAGE), c[1] + v[1] / n * (r + CLEAR_STAGE), m.pos[2])
            log(m.a, f"[副本] 入口路上 {key} 是精英营，先到营外 {round(r + CLEAR_STAGE)} 码集合再一只只清")
            save()
            party.gather(stage)
            return True
        if m.st.get("combat"):
            return False                               # 正在打：交给战斗逻辑
        ok, why = _rested(party)
        if not ok:
            B.log_every(m.a, "dng_clear_rest", 20, f"[副本] 清营前先回血 / 回蓝：{why}")
            time.sleep(3)
            return True
        ents = m.look(limit=80)
        foes = [e for e in ents if e.get("alive", True) and e.get("reaction") == "hostile" and e.get("pos")
                and dist(e["pos"], c) <= r and not T.sapped(e.get("id"))]
        if not foes:
            cl[key] = now
            step["clear_t0"].pop(key, None)
            save()
            log(m.a, f"[副本] 入口路上的营 {key} 清完了（{round(now - t0)} 秒），马上去入口")
            continue
        e = min(foes, key=lambda e: dist(m.pos, e["pos"]))
        B.log_every(m.a, "dng_clear", 15, f"[副本] 清入口路上的营 {key}：还剩 {len(foes)} 只，先拉 {e.get('name')}")
        save()
        B.hunt(m, party, e)
        return True
    return False


def _route_pts(m, ep):
    """队长到入口的路线点（本地寻路，失败用直线），每 PATH_STEP 码一个。"""
    pts = None
    try:
        import lib as _lib
        if _lib._nav is not None:
            pts = _lib._nav.find_path(m.map, tuple(m.pos[:3]), tuple(ep[:3]))
    except Exception:   # noqa: BLE001
        pts = None
    if not pts:
        pts = [tuple(m.pos[:3]), tuple(ep[:3])]
    out = [tuple(pts[0][:3])]
    for p in pts[1:]:
        q = out[-1]
        n = max(1, int(math.dist(p[:2], q[:2]) // PATH_STEP))
        for i in range(1, n + 1):
            out.append((q[0] + (p[0] - q[0]) * i / n, q[1] + (p[1] - q[1]) * i / n, q[2] + (p[2] - q[2]) * i / n))
    return out


def _p941_hold(m, d, step, save, lo, why):
    """P941：入口外营地清不动时把这一步推迟 30 分钟（retry_at，到点自动恢复），返回 True。
    不推迟的情况（返回 False，保持旧行为）：队伍最低 ≥ CAMP_SAFE_LO，或入口 400 码内 120 分钟无死亡。"""
    import brain as B
    try:
        if lo >= CAMP_SAFE_LO or step.get("confirmed"):
            return False                               # 用户 2026-12-01「不准不让去副本」：confirmed 步骤不推迟
        ep = _pos(d["entrance"])
        if B._recent_deaths_near(ep[0], ep[1], 7200, 400) == 0:
            return False
        now = time.time()
        step["retry_at"] = max(step.get("retry_at") or 0, now + 1800)   # 不缩短主 agent 设的更晚的 retry_at
        step["retry_why"] = f"P941 {why}"
        step.pop("clear_t0", None)
        step.pop("clear_blocked_t0", None)
        save()
        log(m.a, f"[P941] {why}，推迟{d['zh']} 30 分钟（最低 {lo} 级，30 分钟后重判）")
        return True
    except Exception as ex:   # noqa: BLE001
        B.log_every(m.a, "p941err3", 300, f"[P941] 推迟判断出错：{repr(ex)[:80]}")
        return False


def _clear_path(m, party, d, step, save):
    """用户 2026-11-27「只打阻挡在进副本路上的怪，打怪要先在怪的警戒范围外停下来，然后再集中火力打怪」：
    沿队长到入口的路线看，警戒范围（tactics.aggro_radius，按队伍最低等级）+ PATH_MARGIN 码压到路线上的活着的敌对怪才算挡路，
    路线旁边够不着的不打。挑路线上最先碰到的那只：全队走到它警戒范围外 STOP_EXTRA 码的路线点停下，等人齐、回满血蓝，
    再按 hunt（开战前分工：远程拉、坦克接、集火）打这一只；打完再看下一只，路上没有挡路的就去入口。
    一趟最多 CLEAR_MAX_S 秒，过了照样走。返回 True 表示这个 tick 用掉了。"""
    import brain as B
    import tactics as T
    now = time.time()
    t0 = step.setdefault("clear_t0", now)
    lo = min((x.level or 1) for x in party.members)
    _p1022 = step.get("id") in CLEAR_MODE
    if _p1022 and now - t0 > CLEAR_MAX_S:
        # P1022：清营模式超时不走进营，重新计时接着清（怪约 5 分钟重生，清多久都比冲进营里被围强）
        step["clear_t0"] = now
        save()
        log(m.a, f"[P1022] 清 {d['zh']} 入口营已 {round((now - t0) / 60)} 分钟，不冲营，重新计时继续逐只拉")
        t0 = now
    # P941：清路超时 / 拉不了不再「照样走」进营（12:02 团灭 4 人）：标 retry_at 推迟 30 分钟，全队去做别的。
    # 解除条件：30 分钟后重判；队伍最低 ≥ CAMP_SAFE_LO；入口附近 120 分钟无死亡（_p941_hold 为 False 时恢复旧行为）
    if now - t0 > CLEAR_MAX_S:
        if _p941_hold(m, d, step, save, lo, "清路超时"):
            return False
        B.log_every(m.a, "dng_clr_max", 120, f"[副本] 清路已经 {round((now - t0) / 60)} 分钟，照样去入口")
        return False
    if m.st.get("combat"):
        return False                                   # 正在打：交给战斗逻辑（集火）
    ep = _pos(d["entrance"])
    pts = _route_pts(m, ep)
    skip = step.setdefault("clear_skip", {})
    foes = []
    blocked = []                                       # P941：路线上被 skip（hunt 拒拉）的怪，仍算挡路
    _ents = m.look(limit=80)
    # P948：入口 400 码内且队伍最低 <CAMP_SAFE_LO 时只拉一组：目标 30 码内其它敌对活怪 ≤2 只、精英一次只拉 1 只（目标 30 码内不能再有别的精英）；
    # 不满足就 skip 30 秒（等怪走开 / 换下一只），30 秒后重判；队伍最低 ≥CAMP_SAFE_LO 或离入口 >400 码不生效
    _p948 = False
    try:
        _p948 = lo < CAMP_SAFE_LO and dist(m.pos, ep) <= 400
        if _p948:
            party._p948_stay = now + 20                # 队员靠拢坦克 / 关 P314·P447（brain._p948_stay_on），每 tick 续 20 秒
    except Exception:   # noqa: BLE001
        _p948 = False
    for e in _ents:
        if not (e.get("alive", True) and e.get("reaction") == "hostile" and e.get("pos")) or T.sapped(e.get("id")):
            continue
        if _p948 and skip.get(str(e.get("id")), 0) <= now:
            try:
                _nb = [o for o in _ents if o is not e and o.get("alive", True) and o.get("reaction") == "hostile" and o.get("pos")
                       and dist(o["pos"], e["pos"]) <= 30]
                _el = B._p845_is_elite(e)
                if len(_nb) > 2 or (_el and any(B._p845_is_elite(o) for o in _nb)):
                    skip[str(e.get("id"))] = now + 30
                    B.log_every(m.a, "p948pull", 30, f"[P948] 不拉 {e.get('name')}：30 码内另有 {len(_nb)} 只敌对怪"
                                f"{'（含精英）' if _el and any(B._p845_is_elite(o) for o in _nb) else ''}，一次只拉一组，等怪走开 / 换下一只（30 秒后重判）")
            except Exception as ex:   # noqa: BLE001
                B.log_every(m.a, "p948perr", 300, f"[P948] 拉怪分组判断出错：{repr(ex)[:80]}")
        if _p1022 and skip.get(str(e.get("id")), 0) <= now:
            # P1022：逐个拉：目标 P1022_NEIGHBOR_R 码内另有 >P1022_NEIGHBOR_MAX 只活怪（或精英旁另有精英）会连带，先拉营边别的
            try:
                _nb = [o for o in _ents if o is not e and o.get("alive", True) and o.get("reaction") == "hostile" and o.get("pos")
                       and dist(o["pos"], e["pos"]) <= P1022_NEIGHBOR_R]
                _el = B._p845_is_elite(e)
                if len(_nb) > P1022_NEIGHBOR_MAX or (_el and any(B._p845_is_elite(o) for o in _nb)):
                    skip[str(e.get("id"))] = now + 30
                    e["_p1022_nb"] = len(_nb)
            except Exception as ex:   # noqa: BLE001
                B.log_every(m.a, "p1022nberr", 300, f"[P1022] 连带判断出错：{repr(ex)[:80]}")
        # P940 已撤回（2026-12-01 12:06）：灰名不算挡路后，全队直接走进入口外 14-16 级 Defias 营，12:02-12:03 死 4 人。
        ar = T.aggro_radius(e.get("level"), lo)
        idx = next((i for i, p in enumerate(pts) if dist(p, e["pos"]) <= ar + PATH_MARGIN), None)
        if idx is None:
            continue
        if skip.get(str(e.get("id")), 0) > now:
            blocked.append((idx, ar, e))
            continue
        foes.append((idx, ar, e))
    if not foes and blocked:
        # P941：剩下的挡路怪全是拉不了的：在 stop 点等最多 CLEAR_BLOCK_WAIT_S 秒（等人到齐 / 回蓝），仍不行就推迟这一步
        try:
            bt0 = step.setdefault("clear_blocked_t0", now)
            if _p1022 and now - bt0 > CLEAR_BLOCK_WAIT_S:
                # P1022：等满了怪还扎在一起：挑路线上连带最少的那只（营边优先）照样在警戒范围外拉，不走进营、不推迟
                step.pop("clear_blocked_t0", None)
                for _b in blocked:
                    _b[2]["_p1022_nb"] = sum(1 for o in _ents if o is not _b[2] and o.get("alive", True) and o.get("reaction") == "hostile"
                                             and o.get("pos") and dist(o["pos"], _b[2]["pos"]) <= P1022_NEIGHBOR_R)
                _pick = min(blocked, key=lambda t: (t[2].get("_p1022_nb", 0), B._p845_is_elite(t[2]), t[0]))
                skip.pop(str(_pick[2].get("id")), None)
                foes.append(_pick)
                blocked.remove(_pick)
                save()
                log(m.a, f"[P1022] 营里的怪等了 {CLEAR_BLOCK_WAIT_S} 秒还扎在一起，挑连带最少的 {_pick[2].get('name')}"
                    f"（旁边 {_pick[2].get('_p1022_nb', 0)} 只）在警戒范围外拉")
            elif now - bt0 > CLEAR_BLOCK_WAIT_S:
                step.pop("clear_blocked_t0", None)
                if _p941_hold(m, d, step, save, lo, "营地合计战力不够"):
                    return False
            else:
                stop = pts[0]
                for p in pts:
                    if all(dist(p, f[2]["pos"]) > f[1] + STOP_EXTRA for f in blocked):
                        stop = p
                    else:
                        break
                save()
                B.log_every(m.a, "p941_wait", 30, f"[P941] 路上 {len(blocked)} 只怪拉不了，在营外等（{round(now - bt0)}/{CLEAR_BLOCK_WAIT_S} 秒）")
                if dist(m.pos, stop) > 8:
                    party.gather(stop)
                else:
                    time.sleep(3)
                return True
        except Exception as ex:   # noqa: BLE001
            B.log_every(m.a, "p941err", 300, f"[P941] 判断出错：{repr(ex)[:80]}")
    if foes and step.pop("clear_blocked_t0", None):
        save()
    if not foes and _p1022 and dist(m.pos, ep) > 70:
        # P1022：look 是第一视角（雾里看不到远处的营怪），「没看到挡路」不等于路通：每次只沿路线前进 P1022_STEP 码再重看，
        # 不整段 gather 到入口（16:57 在 364 码外判定没挡路，整段走进营，16:58:54 盗贼被围死）
        if dist(m.pos, ep) > 450:      # 营外远处：一段走到离入口 420 码的路线点（营怪看不到也够不着）
            _nx = next((p for p in pts if dist(p, ep) <= 420), pts[-1])
        else:
            _nx = next((p for p in pts if dist(p, m.pos) >= P1022_STEP), pts[-1])
        lag = [x for x in party.members if x is not m and (x.st.get("life") or {}).get("state", "alive") == "alive"
               and x.st.get("pos") and x.map == m.map and dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"])) > 25]
        if lag:
            B.log_every(m.a, "p1022lag", 20, "[P1022] 清营推进前等 " + "、".join(x.name for x in lag) + " 跟上")
            party.gather(tuple(m.pos[:3]))
            return True
        B.log_every(m.a, "p1022step", 20, f"[P1022] 前方没看到挡路的怪，沿路线前进 {P1022_STEP} 码再看（离入口 {round(dist(m.pos, ep))} 码）")
        party.gather(_nx)
        return True
    if not foes:
        if step.pop("clear_t0", None):
            save()
            log(m.a, f"[副本] 去 {d['zh']} 入口的路上没有挡路的怪了，去入口")
        return False
    idx, ar, e = min(foes, key=lambda t: (t[0], dist(m.pos, t[2]["pos"])))
    # 停在这只怪（以及同一段挡路的其他怪）警戒范围外 STOP_EXTRA 码的最后一个路线点
    stop = pts[0]
    for p in pts[:idx + 1]:
        if all(dist(p, f[2]["pos"]) > f[1] + STOP_EXTRA for f in foes):
            stop = p
        else:
            break
    if dist(m.pos, stop) > 8:
        B.log_every(m.a, "dng_clr_go", 20, f"[副本] 路上 {e.get('name')}（{e.get('level')} 级，警戒 {ar} 码）挡路，"
                    f"先走到它警戒范围外 {STOP_EXTRA} 码停下（{round(dist(m.pos, stop))} 码）")
        save()
        party.gather(stop)
        return True
    # 用户 2026-11-27「停下来的时候，就要解除跟随」：到了停靠点全队解除跟随，各自站定，不被跟随拖进警戒范围
    if not step.get("_unf_t") or now - step["_unf_t"] > 30:
        try:
            party._unfollow_all()
            step["_unf_t"] = now
            B.log_every(m.a, "dng_clr_unf", 30, f"[副本] 在 {e.get('name')} 警戒范围外停下，全队解除跟随")
        except Exception as ex:   # noqa: BLE001
            B.log_every(m.a, "dng_clr_unf_err", 300, f"[副本] 解除跟随出错：{repr(ex)[:80]}")
    lag = [x for x in party.members if x is not m and (x.st.get("life") or {}).get("state", "alive") == "alive"
           and x.st.get("pos") and dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"])) > 25]
    ok, why = _rested(party)
    if lag or not ok:
        B.log_every(m.a, "dng_clr_wait", 20, f"[副本] 在 {e.get('name')} 警戒范围外停下，等"
                    + ("、".join(x.name for x in lag) + " 跟上" if lag else why))
        if lag:
            party.gather(stop)
        else:
            time.sleep(3)
        return True
    log(m.a, f"[副本] 人齐了，集中火力打挡路的 {e.get('name')}（{e.get('level')} 级，离路线 {round(dist(pts[idx], e['pos']))} 码）")
    save()
    tid = e.get("id")
    B.hunt(m, party, e)
    if party.target != tid:
        skip[str(tid)] = now + 60                     # hunt 判定这只拉不了（会带出一群）：先看下一只
        save()
    return True


STEP_IN = {36: (-14.6, -368.0, 62.0)}   # enter_dungeon 工具说明：死亡矿井落点 (-14.6,-385.5)，出口触发在身后 (-14.4,-393.4)，进去先往前走


EXIT_TRIG = {36: (-14.4, -393.4, 62.0)}   # P963：死亡矿井出口触发点（落点身后）
INSIDE_HOLD_BACK = 40   # P963：副本内离落点超过这么远才走回落点


def enter_one(a):
    """一个人 enter_dungeon；进去了就往前走 15 码，别站在出口触发点旁（后退 / 跟随会走回外面）。"""
    def _map_now():
        s_ = a.call("status") or {}
        return int(str(s_.get("position", "")).split()[3]) if s_.get("position") else None
    try:      # P966 A：enter_dungeon 是开关，已在副本里再调一次就出本；先读真实 map
        if _map_now() in STEP_IN:
            return {"skipped": "already_inside"}
    except Exception:   # noqa: BLE001
        pass
    a._enter_t = time.time()      # P966 A：起跑线程互斥（P960 分支 10 秒内见到就不重复调）
    r = a.call("enter_dungeon")
    try:
        if isinstance(r, dict) and r.get("left"):      # P966 A：返回 left=True 说明把人从本里带出来了，立刻进回去
            log(a, "[P966] enter_dungeon 返回 left，重新进本")
            _p1017_note(getattr(a, "n", None), left=True)
            r = a.call("enter_dungeon")
        if isinstance(r, dict) and r.get("entered"):      # P1017：记进本时间，P1015 / P963 出本 60 秒内不拉他
            _p1017_note(getattr(a, "n", None), entered=True)
        mp = _map_now()
        if mp in STEP_IN:
            try:      # P963：进本瞬间清主世界的撤退 / 冲刺状态（不等下个 tick）
                import brain as _B963
                _B963._p963_clear_state(a)
                a._retreat_goal_map = None
                a._p963_map = mp
            except Exception:   # noqa: BLE001
                pass
            x, y, z = STEP_IN[mp]
            a.call("move_to", x=x, y=y, z=z)
    except Exception:   # noqa: BLE001
        pass
    return r


EXIT_ENTER_R = 60   # P1015：服务器要求 enter_dungeon 时站在入口 / 出口这么近内（回复 "not at a dungeon entrance"）


P1017_COOLDOWN_S = 60       # P1017：同一人进本后这么久内不出本（出本后再进本不拦、不推迟）
P1017_STUCK_S = 150         # P1017：活着、不虚弱的人在外面原地不动超过这么久才算「卡在外面」，才值得出本去接
P1017_COMBAT_HOLD_S = 20    # P1017：服务器回过 "in combat" 后这么久内不再调出本
_P1017_IN = {}              # 名字 → 最近一次进本时间（enter_one 记）
_P1017_OUT = {}             # 名字 → 最近一次出本时间


def _p1017_note(name, entered=None, left=None):
    """P1017：记进 / 出本时间，P1015 / P963 出本据此做冷却。"""
    now = time.time()
    if entered:
        _P1017_IN[name] = now
    if left:
        _P1017_OUT[name] = now


def p1017_stuck_outside(party, m):
    """P1017：真的「卡在外面」的队员：活着、不在复活虚弱 / 跑尸、不在副本图、连续 P1017_STUCK_S 秒位置没动（挪动 <30 码）。
    死亡 / 灵魂 / 跑尸 / 复活虚弱的人不接（他们复活 / 虚弱结束后自己按 P1011 进本）。每 tick 调一次（计时靠调用间隔 <30 秒续算）。"""
    import brain as B
    out = []
    book = party.__dict__.setdefault("_p1017_book", {})
    now = time.time()
    for x in party.members:
        if x is m or x.map in STEP_IN:
            book.pop(x.name, None)
            continue
        ls = (x.st.get("life") or {}).get("state", "alive")
        pos = x.st.get("pos")
        if ls != "alive" or B.res_sick_left(x) > 0 or getattr(x, "_post_res", False) or not pos:
            book.pop(x.name, None)
            continue
        cur = (pos["x"], pos["y"])
        t0, p0, seen = book.get(x.name, (now, cur, now))
        if now - seen > 30 or dist(cur, p0) > 30:      # 隔了太久没看 / 挪动了：重新计时
            t0, p0 = now, cur
        book[x.name] = (t0, p0, now)
        if now - t0 >= P1017_STUCK_S:
            out.append(x)
    return out


def _p1017_may_exit(m, st, atts, now):
    """P1017：能不能现在调出本。返回 (能不能, 原因)。战斗中 / 刚进本 / 刚被服务器回 in combat 都不调（调了也只会报 can't leave while in combat 或把刚进本的人拉出去）。"""
    if st.get("combat") or atts:
        return False, f"战斗中（攻击者 {len(atts)}）"
    if now - getattr(m, "_p1017_combat_t", 0) < P1017_COMBAT_HOLD_S:
        return False, "服务器刚回 in combat"
    ti = _P1017_IN.get(getattr(m.a, "n", None), 0)
    if now - ti < P1017_COOLDOWN_S:
        return False, f"刚进本 {round(now - ti)} 秒（<{P1017_COOLDOWN_S}）"
    return True, ""


def _p1017_exit_call(m, now):
    """P1017：调出本并记录；服务器回 in combat 就记下，一段时间内不再调。"""
    r = m.a.call("enter_dungeon")
    try:
        if isinstance(r, dict):
            if r.get("left"):
                _p1017_note(getattr(m.a, "n", None), left=True)
            elif "in combat" in str(r.get("error")):
                m._p1017_combat_t = now
    except Exception:   # noqa: BLE001
        pass
    return r


def _p1015_real_where(m):
    """P1015：读真实 status（m.st 可能是旧快照，16:01 Linyeshone 早在 map 0，m.st 还是 map 36 的 [-98,-383]）。
    返回 (map, x, y, z, st)；读不到返回 None。读到有效 pos 时同步刷新 m.st。"""
    try:
        s = m.a.call("status")
        if not isinstance(s, dict) or not isinstance(s.get("pos"), dict):
            return None
        mp = s.get("map")
        if mp is None and s.get("position"):
            mp = int(str(s["position"]).split()[3])
        if mp is None:
            return None
        m.st = s
        p = s["pos"]
        return int(mp), p["x"], p["y"], p["z"], s
    except Exception:   # noqa: BLE001
        return None


def inside_hold(m, party, needy_only=False):
    """P963：自己在副本图、队长不在本图时（brain.follower_tick 调用）。返回 True 表示本 tick 用掉。
    用户 2026-12-01 22:20：外面有队员死亡 / 跑尸 / 复活虚弱 → 里面的人走出口触发点出本，去外面汇合（队长负责去灵魂医者接人），
    全队凑齐再按 P960 冲入口一起进；外面全部活着且健康（已在冲入口途中）才在落点 15 码内原地等。
    不用 nav（map 36 没有本地网格）；被打由 common_tick 还手；没有任何推迟 / 封锁。"""
    import brain as B
    mp = m.map
    if mp not in STEP_IN:
        return False
    now = time.time()
    _rw = _p1015_real_where(m)      # P1015：每次先按真实 map / 位置判断，不信 m.st 旧快照
    if _rw is not None and _rw[0] != mp:
        m._p977_t0 = None
        m._p977_giveup = 0
        B.log_every(m.a, "p1015out", 15, f"[P1015] {m.name} 真实 map {_rw[0]}（旧快照 map {mp}），已不在副本里，停止出本接人循环，"
                                        f"交给主世界逻辑（P1011 外面的人冲入口）")
        return False
    st = m.st or {}
    if (st.get("life") or {}).get("state") not in (None, "alive"):
        return False
    hp = st.get("hp_pct") or 100
    atts = [x for x in (st.get("attacker_details") or []) if (x.get("distance") or 99) <= 40]
    if getattr(m, "_following", False):
        m.a.call("stop_follow")
        m._following = False
    # P1017：只接活着、不虚弱、不跑尸、真的卡在外面（原地不动 P1017_STUCK_S 秒）的人；死亡 / 灵魂 / 跑尸 / 复活虚弱的不接，
    # 他们复活后自己按 P1011 进本（16:38–16:41 队长为接死人 8 次进出，每次出本又被 P960 / P1011 冲回去）
    needy = [f"{x.name}（卡在外面）" for x in p1017_stuck_outside(party, m)]
    here = tuple(m.pos[:2]) if _rw is None else (_rw[1], _rw[2])
    sx, sy, sz = STEP_IN[mp]
    ex, ey, ez = EXIT_TRIG[mp]
    # hp<35% 且 ≥3 只围：也走出口（出本 = 怪重置，不算推迟，外面的人冲入口时再进）
    surrounded = hp < 35 and len(atts) >= 3
    # P977：出本接人加期限。90 秒内没出本就放弃 300 秒（退回落点原地等），到期再试；不阻止任何进本
    _g977 = getattr(m, "_p977_giveup", 0) > now
    if not (needy or surrounded):
        m._p977_t0 = None
    _ok1017, _why1017 = True, ""
    if needy or surrounded:      # P1017：战斗中 / 刚进本 60 秒内 / 服务器刚回 in combat 都不出本，继续副本内战斗 / 自保
        _ok1017, _why1017 = _p1017_may_exit(m, st, atts, now)
        if not _ok1017:
            B.log_every(m.a, "p1017hold", 20, f"[P1017] {m.name} 不出本接人：{_why1017}，留在副本里（要接的：{'、'.join(needy) or '被围'}）")
    if (needy or surrounded) and not _g977 and _ok1017:
        why = "、".join(needy) if needy else f"hp {round(hp)}% 被 {len(atts)} 只围"
        if hp < 50:
            try:      # hp<50% 先用药水 / 自保再走
                B._p354_selfheal(m, hp)
            except Exception:   # noqa: BLE001
                pass
        B.log_every(m.a, "p963out", 15, f"[P963出本接人] {m.name} 在副本里，{why}，走出口触发点 {[ex, ey]} 出本去外面汇合"
                                       f"（离出口 {round(dist(here, (ex, ey)))} 码，hp {round(hp)}%，不在里面干等）")
        _r977 = m.a.call("move_to", x=ex, y=ey, z=ez)
        try:      # P977：看 move_to 返回值和位置；连续 2 次没挪动 → enter_dungeon（副本里是开关，等于出本）；90 秒没出本 → 放弃 300 秒
            _s977 = m.__dict__
            if not _s977.get("_p977_t0"):
                _s977.update(_p977_t0=now, _p977_stuck=0, _p977_pos=None, _p977_tchk=now, _p977_calls=0)
            B.log_every(m.a, "p977mt", 15, f"[P977] move_to 出口 返回 {str(_r977)[:80]} 位置 {[round(here[0]), round(here[1])]} "
                                           f"离出口 {round(dist(here, (ex, ey)))} 码")
            if now - _s977["_p977_tchk"] >= 15:
                _dn = dist(here, (ex, ey))
                _pp = _s977["_p977_pos"]
                if _pp is not None and (dist(here, _pp[0]) < 3 or (_dn > 15 and _pp[1] - _dn < 3)):
                    _s977["_p977_stuck"] += 1
                else:
                    _s977["_p977_stuck"] = 0
                _s977["_p977_pos"] = (here, _dn)
                _s977["_p977_tchk"] = now
                if _dn > EXIT_ENTER_R:      # P1015：服务器要求站在出口 60 码内才让 enter_dungeon；远了先 move_to，不调（调了只会报 not at a dungeon entrance）
                    log(m.a, f"[P1015] 离出口 {round(_dn)} 码 >{EXIT_ENTER_R}，先 move_to 出口，到 {EXIT_ENTER_R} 码内再 enter_dungeon")
                    _s977["_p977_stuck"] = 0
                elif _s977["_p977_stuck"] >= 2 and _s977["_p977_calls"] < 2:
                    _s977["_p977_calls"] += 1
                    _s977["_p977_stuck"] = 0
                    _e977 = _p1017_exit_call(m, now)
                    log(m.a, f"[P977] move_to 两次没挪动（离出口 {round(_dn)} 码），改用 enter_dungeon 出本，返回 {str(_e977)[:120]}")
            if dist(here, (ex, ey)) <= EXIT_ENTER_R and _s977["_p977_calls"] < 2 and now - _s977.get("_p1015_t", 0) >= 5:
                _s977["_p1015_t"] = now      # P1015：已在出口 60 码内就直接 enter_dungeon（不等 move_to 卡住），返回值写日志
                _s977["_p977_calls"] += 1
                _e1015 = _p1017_exit_call(m, now)
                log(m.a, f"[P1015] 离出口 {round(dist(here, (ex, ey)))} 码 ≤{EXIT_ENTER_R}，enter_dungeon 出本，返回 {str(_e1015)[:120]}")
            if now - _s977["_p977_t0"] > 90:
                m._p977_giveup = now + 300
                m._p977_t0 = None
                log(m.a, "[P977] 出本接人 90 秒没出本，放弃 300 秒，退回落点原地等（到期再试）")
        except Exception as _e977x:   # noqa: BLE001
            B.log_every(m.a, "p977err", 300, f"[P977] 出本接人检查出错：{repr(_e977x)[:80]}")
        time.sleep(1)
        return True
    if needy_only:      # P966 C：队长在副本里只管「出本接人」，没人需要接就照常打本，不原地等
        return False
    d = dist(here, (sx, sy))
    if d > INSIDE_HOLD_BACK:
        B.log_every(m.a, "p963back", 20, f"[P963] 副本内离落点 {round(d)} 码 >{INSIDE_HOLD_BACK}，走回落点")
        m.a.call("move_to", x=sx, y=sy, z=sz)
    el = now - party.__dict__.setdefault("_p963_wait_t0", {}).setdefault(m.name, now)
    B.log_every(m.a, "p963wait", 60, f"[P963] 副本内等队 {round(el)} 秒（队长在 map {party.leader.map}，外面队员都活着，"
                                     f"位置 {[round(here[0]), round(here[1])]}，离落点 {round(d)} 码）")
    time.sleep(2)
    return True


P1010_JOIN_R = 60      # P1010：冲入口起跑前，活着且健康的队员都要在队长这么近内
P1010_RALLY_S = 300    # P1010：集合总时限，到点带着已到的人照原逻辑出发（不推迟进本）
P1010_RALLY_MIN = 360  # P1010：集合点离入口至少这么远（入口营 350 码外）


def _p1010_lag(m, party, r=P1010_JOIN_R):
    """P1010：活着、同图、不在复活虚弱期、离队长 >r 码的队员。"""
    import brain as B
    out = []
    for x in party.members:
        if x is m or (x.st.get("life") or {}).get("state", "alive") != "alive" or x.map != m.map or not x.st.get("pos"):
            continue
        try:
            if B.res_sick_left(x) > 0 or getattr(x, "_post_res", False):
                continue
        except Exception:   # noqa: BLE001
            pass
        dd = dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"]))
        if dd > r:
            out.append((x, dd))
    return out


def _p1010_rally_point(m, ep, ok=None):
    """P1010：入口 ep 外 ≥P1010_RALLY_MIN 码的集合点：绕入口取 3 档半径 × 24 个方位，排除冻结圈 / 营地圈 / 湖框（ok(pt)=False 的点），挑离队长最近的。没有合格点返回 None。"""
    import brain as B
    if ok is None:
        def ok(pt):
            return not (B._in_camp_zone(m.map, pt) or B.T.in_wet_nogo(m.map, pt))
    best = None
    for r in (P1010_RALLY_MIN + 10, P1010_RALLY_MIN + 40, P1010_RALLY_MIN + 90):
        for k in range(24):
            a = math.radians(15 * k)
            pt = (ep[0] + math.cos(a) * r, ep[1] + math.sin(a) * r, ep[2])
            if not ok(pt):
                continue
            dd = dist(m.pos, pt)
            if best is None or dd < best[0]:
                best = (dd, pt)
    return best[1] if best else None


def _p1010_rally(m, party, ep, d):
    """P1010：队长派「冲入口」前先集合。有人（活着、健康）离队长 >60 码时，队长带全队去入口营 350 码外的安全集合点，等他们都到 60 码内
    再往下走（起跑）；总时限 P1010_RALLY_S 秒，到点照原逻辑带着已到的人走。有人在被打 / 有撤退令（P965）、队长在战斗时不集合。
    返回 True 表示本 tick 已用掉（在集合 / 等人）。出错返回 False（不拦）。"""
    import brain as B
    try:
        now = time.time()
        if now - _JOIN.get("p1010_done", 0) < 600:
            return False
        lag = _p1010_lag(m, party)
        if not lag:
            if "p1010_t0" in _JOIN:
                _JOIN["p1010_done"] = now
                log(m.a, f"[P1010] 集合完成：用时 {round(now - _JOIN['p1010_t0'])} 秒，全队都在队长 {P1010_JOIN_R} 码内")
            return False
        if m.st.get("combat") or (getattr(m.a, "_no_attack_until", 0) or 0) > now or any(
                (x.st.get("attacker_details") or []) for x in party.members if (x.st.get("life") or {}).get("state", "alive") == "alive"):
            return False
        t0 = _JOIN.setdefault("p1010_t0", now)
        if now - t0 >= P1010_RALLY_S:
            _JOIN["p1010_done"] = now
            log(m.a, f"[P1010] 集合超时 {P1010_RALLY_S} 秒，带着已到的人出发；还没到：" + "、".join(f"{x.name} {round(dd)} 码" for x, dd in lag))
            return False
        pt = _JOIN.get("p1010_pt")
        if pt is None or now - _JOIN.get("p1010_pt_t", 0) > 120:
            pt = _p1010_rally_point(m, ep)
            _JOIN["p1010_pt"], _JOIN["p1010_pt_t"] = pt, now
        if pt is None:
            B.log_every(m.a, "p1010nopt", 120, "[P1010] 入口外 350 码找不到合格集合点，不集合，照原逻辑")
            _JOIN["p1010_done"] = now
            return False
        party._p1010_rally = (pt, now)
        B.log_every(m.a, "p1010rally", 15, f"[P1010] 冲入口前先集合：{'、'.join(f'{x.name} {round(dd)} 码' for x, dd in lag)} 离队长 >{P1010_JOIN_R} 码，"
                    f"全队去集合点 {[round(pt[0]), round(pt[1])]}（离入口 {round(dist(pt, ep))} 码），已等 {round(now - t0)} / {P1010_RALLY_S} 秒")
        party.gather(pt)
        time.sleep(2)
        return True
    except Exception as ex:   # noqa: BLE001
        B.log_every(m.a, "p1010err", 300, f"[P1010] 集合判断出错：{repr(ex)[:80]}")
        return False


def _enter(m, party, d, step=None, save=None):
    import brain as B
    ent = d["entrance"]
    ep = _pos(ent)
    if dist(m.pos, ep) > 60:
        if B.maybe_hearth(m, party, list(ep)):
            return True
        # 用户 2026-12-01「不准不让去副本」：confirmed 步骤离入口 ≤DASH_R 码时不再逐只清营（15:05 / 12:02 两次在营里清怪被围、撤退时
        # 被一路追死），直接冲进入口：进副本就脱离营里所有怪
        party._p965_ep = (time.time(), tuple(ep), bool(step and step.get("confirmed")))     # P965：brain._p965_dash 用（有进本步骤才冲入口）
        _dash = bool(step and step.get("confirmed") and dist(m.pos, ep) <= DASH_R)
        if step and step.get("id") in CLEAR_MODE:
            # P1022：清营模式不冲入口（P960 / P1010 集合冲刺都关）；只有 P965 在离入口 ≤P1022_EMERG_R 码被围时才冲（进本即脱战）
            if not B._p960_dash_ep(party):
                _dash = False
            party._p1022_clear = (time.time(), tuple(ep))
            B.log_every(m.a, "p1022mode", 120, f"[P1022] {d['zh']} 入口营：在警戒范围外逐只拉怪清出通道，不冲营")
        _dash_zone = _dash      # P960 重开：350 码内不清营；但 250–350 码只 gather 走到 250 码（营外刷新点稀），≤250 码才起跑
        if _dash_zone and not B._p960_dash_ep(party) and _p1010_rally(m, party, ep, dist(m.pos, ep)):
            return True      # P1010：冲入口前先集合（有总时限）
        if _dash and dist(m.pos, ep) > P960_START_R and not B._p960_dash_ep(party):
            _dash = False
        if _dash:
            # P960 重开：起跑前等队员 ≤45 秒（离队长 >40 码 / 在战斗 / hp<50%），到点必走，不推迟、不封锁
            try:
                if not B._p960_dash_ep(party):
                    _lag960 = [x for x in party.members if x is not m and (x.st.get("life") or {}).get("state", "alive") == "alive"
                               and x.st.get("pos") and x.map == m.map and (dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"])) > 40
                                                        or x.st.get("combat") or (x.st.get("hp_pct") or 100) < 50)]
                    if _lag960:
                        _t960 = _JOIN.setdefault("dash_t", time.time())
                        if time.time() - _t960 < P960_STAGE_S:
                            B.log_every(m.a, "p960stage", 10, f"[P960] 起跑前等 {'、'.join(x.name for x in _lag960)} {round(time.time() - _t960)} / {P960_STAGE_S} 秒内")
                            time.sleep(2)
                            return True
                    _JOIN.pop("dash_t", None)
            except Exception as ex:   # noqa: BLE001
                B.log_every(m.a, "p960stgerr", 300, f"[P960] 起跑前等待判断出错：{repr(ex)[:80]}")
            try:      # P1010：派单日志：每个队员离队长的距离、是否等过集合、集合用时
                _t1010 = _JOIN.pop("p1010_t0", None)
                _w1010 = _t1010 is not None
                _JOIN.pop("p1010_done", None)
                _JOIN.pop("p1010_pt", None)
                _ds = []
                for x in party.members:
                    if x is not m and x.st.get("pos"):
                        _ds.append(f"{x.name} {round(dist(m.pos, (x.st['pos']['x'], x.st['pos']['y'])))} 码"
                                   f"（{(x.st.get('life') or {}).get('state', 'alive')}{'，虚弱' if B.res_sick_left(x) > 0 else ''}）")
                log(m.a, f"[P1010] 派单冲入口：离入口 {round(dist(m.pos, ep))} 码；队员离队长 " + "、".join(_ds)
                    + f"；等待集合={'是' if _w1010 else '否'}，集合用时 {round(time.time() - _t1010) if _w1010 else 0} 秒")
            except Exception as ex:   # noqa: BLE001
                B.log_every(m.a, "p1010logerr", 300, f"[P1010] 派单日志出错：{repr(ex)[:80]}")
            party._dng_dash = (time.time() + 180, tuple(ep))     # brain._strong_flee：冲入口途中被围就往入口跑，不往外撤
            B.log_every(m.a, "dng_dash", 20, f"[副本] 离 {d['zh']} 入口 {round(dist(m.pos, ep))} 码，不清营，直接冲进入口")
        elif _dash_zone:
            # P960 重开：250–350 码内不清营、不设冲入口：gather 到「入口方向 240 码处」（营外刷新点稀），到了下一轮再起跑
            try:
                # P965：22:39:03 离入口 353→240 码 gather 时 22:39:32 起有人被打，没设 _dng_dash，全队被 P314 / P948 / P942 往圈外拉，4 人死。
                # 任何活着的成员正被攻击 / 有撤退令时，直接起跑（不等集合、不等人），enter_dungeon 就是撤退
                if any((x.st.get("attacker_details") or []) for x in party.members
                       if (x.st.get("life") or {}).get("state", "alive") == "alive") \
                        or (getattr(m.a, "_no_attack_until", 0) or 0) > time.time():
                    party._dng_dash = (time.time() + 180, tuple(ep))
                    B.log_every(m.a, "p965gdash", 20, f"[P965] 离入口 {round(dist(m.pos, ep))} 码集合途中有人被打 / 有撤退令，不集合了，直接冲入口进本")
                    return True
                _dd = dist(m.pos, ep)
                _f = (_dd - (P960_START_R - 10)) / _dd
                _sp = (m.pos[0] + (ep[0] - m.pos[0]) * _f, m.pos[1] + (ep[1] - m.pos[1]) * _f, ep[2])
                B.log_every(m.a, "p960stg1", 20, f"[P960] 离 {d['zh']} 入口 {round(_dd)} 码，先集合到离入口 {P960_START_R - 10} 码处再起跑")
                party.gather(_sp)
                return True
            except Exception as ex:   # noqa: BLE001
                B.log_every(m.a, "p960stg1err", 300, f"[P960] 集合点计算出错：{repr(ex)[:80]}")
        elif step is not None and _clear_path(m, party, d, step, save or (lambda: None)):
            return True
        if step is not None and (step.get("retry_at") or 0) > time.time():
            return False                               # P941：_clear_path 已把这步推迟，不再发「全队去入口」
        # 主会话 2026-11-26 23:46：23:39 队长带队去入口时 Linyeshfour 落后 151 码就出发，23:41:30 队长一个人走在前面
        # （队友 189–389 码外）被 Defias Pillager 打死。入口外是 Moonbrook 精英营：活着的队员离队长 > JOIN_R 码时
        # 先原地等他们跟上（每次最多 JOIN_MAX_S 秒），人齐了再出发
        # P947：14:35:40 牧师落单（离队长 157–186 码）被围死，JOIN_MAX_S 到点后照样发「全队去入口」。入口 400 码内且队伍最低
        # <CAMP_SAFE_LO 级时：10 分钟内入口附近有死亡就把集合距离缩到 40 码；有人 >100 码时 JOIN_MAX_S 到点也不走，
        # 最多再等到 P947_JOIN_HARD_S（到点降级为原来的「照样走」，不会无限等）；≥CAMP_SAFE_LO 级或离入口 >400 码不生效
        _jr, _jmax = JOIN_R, JOIN_MAX_S
        _p947 = False
        try:
            _p947 = dist(m.pos, ep) <= 400 and B._min_lvl(party) < CAMP_SAFE_LO
            if _p947 and B._recent_deaths_near(ep[0], ep[1], 600, 400) > 0:
                _jr = 40
        except Exception as ex:   # noqa: BLE001
            B.log_every(m.a, "p947err", 300, f"[P947] 判断出错：{repr(ex)[:80]}")
        lag = [x for x in party.members if x is not m and (x.st.get("life") or {}).get("state", "alive") == "alive"
               and x.st.get("pos") and x.map == m.map and dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"])) > _jr]
        if _p947 and any(dist(m.pos, (x.st["pos"]["x"], x.st["pos"]["y"])) > 100 for x in lag):  # lag 已按同图过滤（P963）
            _jmax = P947_JOIN_HARD_S
            B.log_every(m.a, "p947join", 30, f"[P947] 有人离队长 >100 码，入口营外不放行，最多等 {P947_JOIN_HARD_S} 秒")
        if lag and not m.st.get("combat") and not _dash:
            t0 = _JOIN.setdefault("t", time.time())
            if time.time() - t0 < _jmax:
                B.log_every(m.a, "dng_join", 30, f"[副本] 去 {d['zh']} 入口前等队员跟上："
                            + "、".join(f"{x.name} {round(dist(m.pos, (x.st['pos']['x'], x.st['pos']['y'])))} 码" for x in lag)
                            + f"（已等 {round(time.time() - t0)} 秒）")
                time.sleep(3)
                return True
        _JOIN.pop("t", None)
        # P933：08:28–08:48 影牙城堡入口 4000 码外 goto 零移动被拒，每 5 秒重发「全队去入口」2053 次、0 经验。
        # 同一入口连续 ≥6 次发令、3 分钟内队长位置变化 <30 码：这一步 30 分钟后再试（retry_at，到点自动恢复，不是永久跳过），先做别的
        try:
            _now = time.time()
            _s = _STALL.get(d["zh"])
            if not _s or _now - _s["t0"] > 180 or dist(m.pos, _s["p"]) >= 30:
                _s = _STALL[d["zh"]] = {"t0": _now, "p": tuple(m.pos[:2]), "n": 0}
            _s["n"] += 1
            if _s["n"] >= 6 and step is not None:
                step["retry_at"] = _now + (180 if step.get("confirmed") else 1800)   # confirmed：3 分钟后就重试
                _STALL.pop(d["zh"], None)
                (save or (lambda: None))()
                log(m.a, f"[P933] {d['zh']} 入口走不到（{round(dist(m.pos, ep))} 码，3 分钟没挪动），30 分钟后再试，先做别的")
                return False
        except Exception as ex:   # noqa: BLE001
            B.log_every(m.a, "p933err", 300, f"[P933] 判断出错：{repr(ex)[:80]}")
        log(m.a, f"[副本] 全队去 {d['zh']} 入口（{round(dist(m.pos, ep))} 码，{B.eta_txt(dist(m.pos, ep))}）")
        party.gather(ep)
        return True
    # 用户 2026-11-26「打副本需要先看攻略，按照攻略组织队伍」：进本前按 GUIDE 检查编队（坦克 / 治疗在、活着），
    # 全队在入口 ENTRY_GATHER_R 码内集合、回满血蓝再一起进；第一次到入口时把攻略要点写进日志
    g = GUIDE.get((step or {}).get("id")) or {}
    if g:
        if step is not None and not step.get("briefed"):
            step["briefed"] = True
            (save or (lambda: None))()
            log(m.a, f"[副本攻略] {d['zh']}：{g['party']}；" + "；".join(g["notes"]))
        alive = [x for x in party.members if (x.st.get("life") or {}).get("state", "alive") == "alive"]
        miss = [r for r, cls in g.get("need", {}).items() if not any(x.cls in cls for x in alive)]
        if miss:
            B.log_every(m.a, "dng_need", 60, f"[副本攻略] 缺{'、'.join(miss)}（死了或不在队里），等复活再进")
            time.sleep(3)
            return True
        far = [x for x in alive if x.st.get("pos") and x.map != d["map"] and dist(ep, (x.st["pos"]["x"], x.st["pos"]["y"])) > ENTRY_GATHER_R]
        if step and step.get("confirmed"):
            # 用户 2026-12-01「不准不让去副本」：入口在营地里，原地集合 / 回满会被营里的怪围死。到了入口 60 码内就各自 enter_dungeon，
            # 没到的人继续往入口冲（enter_dungeon 在入口 ~60 码内有效），进去后在里面集合回血
            far = [x for x in far if dist(ep, (x.st["pos"]["x"], x.st["pos"]["y"])) > 55]
            if far:
                B.log_every(m.a, "dng_dash_in", 15, "[副本] 到入口了，先进去的进去，还没到的接着冲：" + "、".join(
                    f"{x.name} {round(dist(ep, (x.st['pos']['x'], x.st['pos']['y'])))} 码" for x in far))
                party._dng_dash = (time.time() + 180, tuple(ep))
                for x in alive:
                    if x not in far and x.map != d["map"]:
                        threading.Thread(target=enter_one, args=(x.a,), daemon=True).start()
                party.gather(ep)
                return True
        elif far:
            B.log_every(m.a, "dng_gather", 30, f"[副本攻略] 在入口集合再进：等 "
                        + "、".join(f"{x.name} {round(dist(ep, (x.st['pos']['x'], x.st['pos']['y'])))} 码" for x in far))
            party.gather(ep)
            return True
        ok, why = _rested(party)
        if not ok and not (step and step.get("confirmed")):
            B.log_every(m.a, "dng_rest_in", 30, f"[副本攻略] 进本前先回满：{why}")
            time.sleep(3)
            return True
    got = party.grab_followers()
    try:
        res = {}

        def one(x):
            res[x.name] = enter_one(x.a)
        ts = [threading.Thread(target=one, args=(x,)) for x in party.members if x.map != d["map"]]   # P963：已在里面的人不再 enter_dungeon
        [t.start() for t in ts]
        [t.join(30) for t in ts]
        log(m.a, f"[副本] 进 {d['zh']}：" + "；".join(f"{k} {str(v)[:60]}" for k, v in res.items()))
    finally:
        party.release(got)
    time.sleep(3)
    return True


def _leave(m, party, d):
    import brain as B
    log(m.a, f"[副本] {d['zh']} 必打首领都打过了，全队炉石出副本")
    try:
        party._unfollow_all()
    except Exception:   # noqa: BLE001
        pass
    time.sleep(1.5)
    ts = [threading.Thread(target=x.a.call, args=("use_item",), kwargs={"item": "Hearthstone"}) for x in party.members]
    [t.start() for t in ts]
    [t.join(20) for t in ts]
    try:
        B._mark_hearth(party)
    except Exception:   # noqa: BLE001
        pass
    time.sleep(12)


def tick(m, party, step, save):
    """执行一次。step 是 orders.json 里的这一步（dict，可写 killed / done）；save() 写盘。返回 True 表示这个 tick 用掉了。"""
    import brain as B
    import tactics as T
    d = data(step.get("id"))
    if not d:
        step["done"] = True
        save()
        log(m.a, f"[副本] 找不到副本资料 {step.get('id')}，跳过这一步")
        return False
    try:
        # P933：入口走不到被标 retry_at 的步骤，到点前不再发「全队去入口」；到点清标记自动重试
        _ra = step.get("retry_at")
        if _ra and m.map != d["map"]:
            if time.time() < _ra:
                B.log_every(m.a, "p933_wait", 600, f"[P933] {d['zh']} 入口走不到，还有 {round((_ra - time.time()) / 60)} 分钟再试，先做别的")
                return False
            step.pop("retry_at", None)
            save()
            log(m.a, f"[P933] {d['zh']} 30 分钟到，重新去入口")
    except Exception as ex:   # noqa: BLE001
        B.log_every(m.a, "p933err2", 300, f"[P933] retry_at 判断出错：{repr(ex)[:80]}")
    killed = step.setdefault("killed", [])
    must = [b for b in d["bosses"] if not b.get("optional")]
    if m.map != d["map"]:
        if all((b.get("name") or b.get("object")) in killed for b in must):
            step["done"] = True
            save()
            log(m.a, f"[副本] {d['zh']} 打完了")
            return False
        lo = min((x.level or 0) for x in party.members)
        if lo < d["min_level"]:
            log(m.a, f"[副本] 队伍最低 {lo} 级，{d['zh']} 要 {d['min_level']} 级，先不去")
            return False
        # P447：16:20 P441 的 300 秒拦路到期后又发「全队去入口」，22 分钟再死 3 人（累计 6 人次）。
        # 入口 400 码内 30 分钟已死 ≥3 人次：不去入口（不是跳过这一步，orders 由用户定），回去做别的，30 分钟后再评估
        try:
            _ep, _n447 = _pos(d["entrance"]), 0
            # P581：窗口 30 分钟→120 分钟（22:17–22:41 死 8 人次、23:04–23:09 又 8 人次，30 分钟窗口放行得太早）
            _n447 = B._recent_deaths_near(_ep[0], _ep[1], 7200, 400)
        except Exception:   # noqa: BLE001
            _n447 = 0
        # P451：P447 只按「30 分钟无新死亡」放行，16:54 放行后 11 分钟同圈团灭 6 人次。
        # 入口 400 码内近 2 小时死亡 ≥6 人次：阻断到全队最低等级 ≥20（或 orders 该步写 "confirmed": true，即用户确认）
        try:
            _n451 = B._recent_deaths_near(_ep[0], _ep[1], 86400, 400)   # P455：2 小时窗口约 19:05 自己松开，改 24 小时
        except Exception:   # noqa: BLE001
            _n451 = 0
        if _n451 >= 6 and lo < 20 and not step.get("confirmed"):
            B.log_every(m.a, "p451_dng", 120,
                        f"[P451] {d['zh']} 入口 400 码内 24 小时已死 {_n451} 人次，队伍最低 {lo} 级 <20，不去入口（等升级或用户确认），做别的")
            return False
        # 用户 2026-11-26 23:55「照常进本，不设暂停条件，无非武器坏了」：步骤写了 confirmed 时不按死亡次数挡入口
        if _n447 >= 2 and not step.get("confirmed"):   # P581：阈值 3→2 人次
            B.log_every(m.a, "p447_dng", 120,
                        f"[P447][P581] {d['zh']} 入口 400 码内 120 分钟已死 {_n447} 人次（≥2），先不去入口"
                        f"（下次评估：120 分钟内死亡 <2 人次 且 状态达标；最早约在最早一次死亡后 120 分钟），做别的")
            return False
        # P581：放行还要看状态（不能只靠时间）：五人活着、无复活虚弱、耐久 ≥80%、血蓝 ≥90%；离入口 250 码外时才查（到了入口由 _enter 集合）
        try:
            if not step.get("confirmed") and dist(m.pos, _pos(d["entrance"])) > 250:
                _bad = []
                for x in party.members:
                    s = x.st or {}
                    pw = s.get("power") or {}
                    if (s.get("life") or {}).get("state", "alive") != "alive":
                        _bad.append(f"{x.name} 没复活")
                    elif B.res_sick_left(x) > 0 or getattr(x, "_post_res", False):
                        _bad.append(f"{x.name} 复活虚弱")
                    elif B.durability_min(x) < DNG_DUR_MIN:
                        # 用户 2026-12-01「按建议全部处理」：03:56–06:23 盗贼耐久 55% 一直卡 80% 门槛，2.5 小时没进本。
                        # 耐久不够就让队长带去修（_repair_now），不再原地等
                        _bad.append(f"{x.name} 耐久 {round(B.durability_min(x) * 100)}%（先去修）")
                        x._repair_now = True
                    elif (s.get("hp_pct") or 100) < DNG_HPMP_MIN or (pw.get("type") == "mana" and (pw.get("pct") or 100) < DNG_HPMP_MIN):
                        _bad.append(f"{x.name} 血 {s.get('hp_pct')}% 蓝 {pw.get('pct')}%")
                if _bad:
                    B.log_every(m.a, "p581_ready", 120, f"[P581] {d['zh']} 先不去入口：" + "、".join(_bad)
                                + f"（全员活着、无虚弱、耐久 ≥{round(DNG_DUR_MIN * 100)}%、血蓝 ≥{DNG_HPMP_MIN}% 才出发；"
                                  "路上会回血回蓝，到入口由 _enter 再集合）")
                    return False
        except Exception as ex:   # noqa: BLE001
            B.log_every(m.a, "p581_err", 300, f"[P581] 入口状态检查出错：{repr(ex)[:80]}")
        return _enter(m, party, d, step, save)
    _INSIDE["t"] = time.time()
    inside_names(d["map"])
    ents = m.look(limit=60)
    m.loot_nearby(30, ents)
    # 1) 先清身边的怪：已经在打我们的立刻打；没进战的一组，等全队血蓝够、战力评估打得过再拉（一次只拉一组）
    near = [e for e in ents if T.hostile_alive(e) and (e.get("distance") or 99) <= TRASH_R
            and e.get("reaction") == "hostile" and not T.sapped(e.get("id"))]
    hot = [e for e in near if (e.get("target") or {}).get("name") in {x.name for x in party.members}
           or (e.get("hp") or {}).get("pct", 100) < 100]
    if hot:
        B.hunt(m, party, T.pick_target(hot, ents, m.pos))
        return True
    pull = [e for e in ents if T.hostile_alive(e) and (e.get("distance") or 99) <= PULL_R
            and e.get("reaction") == "hostile" and not T.sapped(e.get("id"))]
    if pull:
        ok, why = _rested(party)
        if not ok:
            B.log_every(m.a, "dg_rest", 30, f"[副本] 下一组怪先不拉：{why}，等回满（最多 {REST_MAX_S} 秒）")
            if time.time() - (_REST.get("t") or time.time()) < REST_MAX_S:
                _REST.setdefault("t", time.time())
                time.sleep(3)
                return True
        _REST.pop("t", None)
        e = T.pick_target(pull, ents, m.pos)
        try:
            import power as PW
            a = PW.assess(m, party, e, ents)
            if a["act"] != "go":
                B.log_every(m.a, f"dg_pw:{e.get('id')}", 30, f"[副本] 这组打不过（{a['txt']}），等人到齐 / 回满再拉")
                time.sleep(3)
                return True
            B.log_every(m.a, f"dg_pull:{e.get('id')}", 30, f"[副本] 拉怪：{a['txt']}")
        except Exception:   # noqa: BLE001
            pass
        B.hunt(m, party, e)
        return True
    # 2) 下一个首领 / 物体
    nxt = next((b for b in d["bosses"] if (b.get("name") or b.get("object")) not in killed), None)
    if nxt is None:
        _leave(m, party, d)
        step["done"] = True
        save()
        return True
    key = nxt.get("name") or nxt.get("object")
    bp = (nxt["x"], nxt["y"], nxt["z"])
    if nxt.get("name"):
        boss = next((e for e in ents if e.get("name") == key and e.get("alive", True)), None)
        if boss and (boss.get("distance") or 99) <= 60:
            ok, why = _rested(party)
            if not ok and time.time() - (_REST.get("t") or time.time()) < REST_MAX_S:
                _REST.setdefault("t", time.time())
                B.log_every(m.a, "dg_bossrest", 30, f"[副本] 打 {key} 前先回满：{why}")
                time.sleep(3)
                return True
            _REST.pop("t", None)
            log(m.a, f"[副本] 打首领 {key}（{nxt.get('level')} 级）：{BOSS_NOTES.get(key, '')}")
            B.hunt(m, party, boss)
            return True
        if dist(m.pos, bp) <= AT_BOSS_R:
            killed.append(key)
            save()
            log(m.a, f"[副本] {key} 不在了（已打死），下一个")
            return True
    else:
        if dist(m.pos, bp) <= 8:
            for nm in (key, nxt.get("then")):
                o = next((e for e in m.look(limit=60) if e.get("kind") == "object" and e.get("name") == nm), None) if nm else None
                if o:
                    goto(m.a, *o["pos"], tol=2.5, timeout=20)
                    r = m.a.call("use_object", target=o["id"])
                    log(m.a, f"[副本] 使用 {nm}：{str(r)[:80]}")
                    time.sleep(2)
            killed.append(key)
            save()
            return True
    B.log_every(m.a, f"dgo:{key}", 30, f"[副本] 去 {key}（{round(dist(m.pos, bp))} 码）")
    goto(m.a, *bp, tol=6 if nxt.get("name") else 3, timeout=40, max_legs=4)
    return True
