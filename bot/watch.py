"""战场观察（用户 2026-11-21）：

「每个角色都要保持对战场的观察，包括主坦克在攻击的目标，附近 60 码内所有敌对目标的目标，
判断自己和队友是否有危险，提供援助。太远的目标要先靠近再释放技能。」

scan()        每个角色用自己这一轮 look 的结果，看 60 码内活着的敌对怪各自在打谁（实体的 target 字段），
              加上主坦克当前的目标（坦克这个玩家实体的 target 字段），给每个队友算危险程度。
pick_assist() 不在战斗、或手上没有集火目标时，按「救有危险的治疗/远程 > 主坦克的目标 > 打我的怪 > 打队友的怪」挑一只去打。
peel()        战斗中的输出职业：有怪在打有危险的治疗/远程、坦克又没在管时，换过去打它（同一只怪 8 秒内只换一次）。
approach()    施法前：目标在法术射程外就先走近到射程内再放（brain._cast_wait 调用）。
"""
import time

from lib import dist, log

WATCH_R = 60            # 观察半径（码）
PEEL_GAP = 8            # 同一只怪这么多秒内只为它换一次目标
FINISH_PCT = 20         # 当前目标血量低于这个百分比时先打完，不换
APPROACH_MAX = 45       # 目标比射程远出这么多码以上就不走（交给原来的走位 / 追队逻辑）
APPROACH_S = 6          # 走近最多花这么多秒

_ST = globals().get("_ST") or {"peel_t": {}, "log_t": {}}


def _log_every(m, key, secs, msg):
    k = (m.name, key)
    now = time.time()
    if now - _ST["log_t"].get(k, 0) >= secs:
        _ST["log_t"][k] = now
        log(m.a, msg)


def remember(m, ents):
    """look 的结果按 id 记下来（施法前算距离用）；顺便记每只怪的血量，给 ttd() 估算还能活几秒。"""
    now = time.time()
    m._seen = (now, {e["id"]: e for e in ents if e.get("id") is not None})
    hh = _ST.setdefault("mobhp", {})
    for e in ents:
        if e.get("kind") != "creature" or e.get("id") is None:
            continue
        pct = (e.get("hp") or {}).get("pct")
        if pct is None:
            continue
        h = hh.setdefault(e["id"], [])
        if not h or now - h[-1][0] >= 0.3:
            h.append((now, pct))
            del h[:-24]
    if len(hh) > 600:                                    # 清掉 2 分钟没更新的怪
        for k in [k for k, v in hh.items() if not v or now - v[-1][0] > 120]:
            hh.pop(k, None)


TTD_WIN = 4.0      # 用最近这么多秒的掉血算速度


def ttd(eid):
    """目标按最近 TTD_WIN 秒的掉血速度还能活几秒；样本不够或没在掉血返回 None。
    （用户 2026-11-21「法术中断率为什么这么高」：能对上施放记录的 159 次中断里 158 次是目标在读条中被队友打死）"""
    h = _ST.get("mobhp", {}).get(eid) or []
    now = time.time()
    w = [s for s in h if now - s[0] <= TTD_WIN]
    if len(w) < 2 or w[-1][0] - w[0][0] < 0.8:
        return None
    pk = max(w, key=lambda s: s[1])
    if pk[0] >= w[-1][0] or pk[1] <= w[-1][1]:
        return None
    rate = (pk[1] - w[-1][1]) / (w[-1][0] - pk[0])
    left = w[-1][1] - rate * (now - w[-1][0])
    return max(0.0, left / rate)


def _roles(party):
    try:
        import rolectl as RC
        return RC.ensure_roles(party) or {}
    except Exception:   # noqa: BLE001
        return {}


def _tgt_id(e):
    t = e.get("target")
    return t.get("id") if isinstance(t, dict) else None


def _tgt_name(e):
    t = e.get("target")
    return t.get("name") if isinstance(t, dict) else None


def _hostile(e):
    return e.get("kind") == "creature" and e.get("alive", True) and e.get("reaction") == "hostile"


def _skip(party, e):
    """不去打的怪：够不到 / 服务器残留、被控制着（变羊、闷棍、分工控制中）、打不过的高级 / 稀有怪。"""
    import tactics as T
    now = time.time()
    if T.is_bad(e["id"]) or T.sapped(e["id"]):
        return "够不到或被闷棍"
    if party is not None and party.__dict__.get("cc", {}).get(e["id"], 0) > now:
        return "被控制中"
    try:
        import brain as B
        if B._strong_mob(party, e):
            return "打不过"
    except Exception:   # noqa: BLE001
        pass
    return None


def scan(m, party, ents):
    """返回观察结果：
    tank / tank_target：主坦克的名字和他正在打的怪（实体）；
    threats：[(怪, 被打的队友 Member)]，60 码内活着的敌对怪里目标是我方的；
    danger：{队友名: (分数, 原因)}，分数 ≥2 算有危险。"""
    out = {"tank": None, "tank_target": None, "threats": [], "danger": {}}
    if party is None:
        return out
    roles = _roles(party)
    members = {x.name: x for x in party.members}
    tank = next((n for n, r in roles.items() if r == "tank" and n in members), None) or party.leader.name
    out["tank"] = tank
    vis = {e["id"]: e for e in ents if e.get("id") is not None}
    if tank == m.name:
        tid = getattr(m, "_cur_eid", None) if getattr(m, "_fighting", False) else None
    else:
        te = next((e for e in ents if e.get("kind") == "player" and e.get("name") == tank), None)
        tid = _tgt_id(te) if te else None
    tt = vis.get(tid) if tid else None
    # 只算已经交上手的怪（掉血了，或它在打我方的人）：坦克刚选中、还没拉的怪不算，免得远程抢在坦克前面开怪
    if tt and _hostile(tt) and tt.get("distance", 99) <= WATCH_R and \
            ((tt.get("hp") or {}).get("pct", 100) < 100 or _tgt_name(tt) in members):
        out["tank_target"] = tt
    seen = set()
    for e in ents:
        if not _hostile(e) or e.get("distance", 99) > WATCH_R:
            continue
        vn = _tgt_name(e)
        if vn in members:
            out["threats"].append((e, members[vn]))
            seen.add(e["id"])
    # attacker_details 里有、我视野里也有、但 target 字段还没刷新的怪也算
    for x in party.members:
        for a in x.st.get("attacker_details") or []:
            e = vis.get(a.get("id"))
            if e and e["id"] not in seen and _hostile(e) and e.get("distance", 99) <= WATCH_R:
                out["threats"].append((e, x))
                seen.add(e["id"])
    by = {}
    for e, x in out["threats"]:
        by.setdefault(x.name, []).append(e)
    for name, mobs in by.items():
        x = members[name]
        hp = x.st.get("hp_pct", 100) or 0
        role = roles.get(name, "")
        score, why = 0, []
        if role == "healer":
            score += 2                     # 治疗被怪打就算有危险：治疗倒了全队跟着倒
            why.append("治疗被怪打")
        elif role == "ranged":
            score += 1
            why.append("远程被怪打")
        if len(mobs) >= 2:
            score += 1
            why.append(f"{len(mobs)} 只在打")
        if hp < 50:
            score += 1
            why.append(f"血量 {hp}%")
        if hp < 30:
            score += 1
        out["danger"][name] = (score, "，".join(why))
    return out


def _res_sick(m):
    """P347：复活虚弱期内（_res_sick_until 还没到）。"""
    return (getattr(m, "_res_sick_until", 0) or 0) > time.time()


def _victim_ok(x):
    return (x.st.get("life") or {}).get("state", "alive") == "alive"


def pick_assist(m, party, ents):
    """不在战斗 / 没有集火目标时挑一只该去打的怪，返回 (实体, 原因) 或 None。"""
    if party is None:
        return None
    if _res_sick(m):
        return None                    # P347：复活虚弱期不过去协助 / 帮忙（15:31 复活 74 秒内走进怪群死 3 人次）
    if retreat_active(m):              # P657：撤退令有效期内不挑怪去打 / 协助（同 peel）
        _log_every(m, "p657pick", 20, f"[P657] 撤退令有效（{retreat_source(m)}），不挑怪协助")
        return None
    if party_retreat_active(m, party):     # P904：队长喊的全队撤也算
        _log_every(m, "p904pick", 20, "[P904] 全队撤退令有效，不挑怪协助")
        return None
    _sw836 = swarm_active(m, party)    # P836：怪群刚判「全队打不过」：只处理在打自己的怪，不过去协助 / 帮忙别人
    if _sw836:
        _log_every(m, "p836pick", 20, f"[P836] 怪群刚判打不过（{_sw836}），只处理在打自己的怪，不过去协助队友")
    w = scan(m, party, ents)
    cands = []
    # P447：16:20–16:24 Westfall Moonbrook 营地 P314 只拦了赶路协助，这里的「[观察] 协助 / [进战]」照常发生，3 人连死。
    # 自己在营地危险区内且 30 分钟内这一带已有人死过：只处理在打自己的怪，不过去协助别人 / 主坦克的目标
    _hot447 = 0
    try:
        import brain as _b447
        _p447 = m.pos
        _hot447 = _b447._camp_hot(0, (_p447[0], _p447[1])) if _p447 else 0
    except Exception:   # noqa: BLE001
        _hot447 = 0
    if _hot447:
        _log_every(m, "p447_noassist", 30, f"[P447] 在营地危险区内（30 分钟内已死 {_hot447} 人次），只处理在打自己的怪，不过去协助队友")
    # P995：自己在岸上时，水里的怪（湖框或游过时记下水面的水域）只在它打我时才处理，不下水去协助别人 / 主坦克
    def _wet995(e):
        try:
            import tactics as _T995
            return not (m.st or {}).get("swimming") and _T995.mob_in_water(m.map, e.get("pos"))
        except Exception:   # noqa: BLE001
            return False
    for e, x in w["threats"]:
        if not _victim_ok(x) or (_skip(party, e) and x is not m):
            continue
        if (_hot447 or _sw836) and x is not m:
            continue
        if x is not m and _wet995(e):
            _log_every(m, "p995watch", 30, f"[P995] {e.get('name')} 在水里打 {x.name}，我在岸上，不下水协助")
            continue
        sc, why = w["danger"].get(x.name, (0, ""))
        if x is m:
            cands.append((1, e, f"{e['name']} 在打我"))
        elif sc >= 2:
            cands.append((3, e, f"{e['name']} 在打 {x.name}（{why}），过去帮忙"))
        else:
            cands.append((0, e, f"{e['name']} 在打 {x.name}，协助"))
    tt = w["tank_target"]
    if tt and _wet995(tt):
        _log_every(m, "p995watcht", 30, f"[P995] 主坦克 {w['tank']} 的目标 {tt.get('name')} 在水里，我在岸上，不下水协助")
        tt = None
    if tt and not _skip(party, tt) and not _hot447 and not _sw836:
        cands.append((2, tt, f"主坦克 {w['tank']} 在打 {tt['name']}，协助"))
    if not cands:
        return None
    cands.sort(key=lambda c: (-c[0], c[1].get("distance", 99)))
    _, e, why = cands[0]
    return e, why


def retreat_source(m):
    """P705：撤退令来源。"no_attack_until"（自己判撤退 / 喊撤写的）、"retreat_goal"（撤退点没走到），没有撤退令返回 None。
    战斗标记残留的走路保护在 a._stale_combat_until，不算撤退令。出错当作无撤退令。"""
    try:
        a = m.a
        now = time.time()
        if now < getattr(a, "_no_attack_until", 0):
            return "no_attack_until"
        rg = getattr(a, "_retreat_goal", None)
        if rg and now < rg[0]:
            p = m.pos
            if not p or dist((p[0], p[1]), (rg[1], rg[2])) > 25:
                return "retreat_goal"
    except Exception:   # noqa: BLE001
        pass
    return None


P836_SWARM_S = 120    # P836：「全队打不过」的怪群记录有效期（秒）
P836_SWARM_R = 150    # P836：离怪群记录点这么近（码）算同一片怪群


def swarm_active(m, party):
    """P836：01:25 赶路战力 / P441 已判 8 只怪群「全队打不过」，01:27 队友仍「过去帮忙 / 换过去打它」走进去，5 人团灭。
    brain._p836_note_swarm 在赶路战力判 skip / wait、P441 拦下 ≥4 只怪时写 party._p836_swarm=(时间, x, y, 说明)；
    P836_SWARM_S 秒内、离记录点 P836_SWARM_R 码内返回说明文字，否则 ""。出错当作没有。"""
    try:
        r = getattr(party, "_p836_swarm", None)
        p = m.pos
        if r and p and time.time() - r[0] <= P836_SWARM_S and dist((p[0], p[1]), (r[1], r[2])) <= P836_SWARM_R:
            return r[3]
    except Exception:   # noqa: BLE001
        pass
    return ""


def retreat_active(m):
    """P657：撤退令有效期内（_no_attack_until 未过期，或 _retreat_goal 未过期且离撤退点 >25 码）。
    peel / pick_assist / brain 的「协助」分支 / P557·P600 共用这一个判断。出错当作无撤退令。
    P705：来源见 retreat_source；残留战斗标记（_stale_combat_until）不再算。"""
    return retreat_source(m) is not None


P904_HOLD_S = 45     # P904：队长喊撤后这么多秒内（或 party._retreat 未过期时）全队不协助 / 不拉仇恨；到点或走到撤退点 25 码内即解除


def party_retreat_active(m, party):
    """P904：18:20:21 队长 P515 喊「全队撤」，队员自己的 _no_attack_until 没设（只有队长设），a2 / a3 / a5 随后 11 次协助 / Taunt / 换目标，66 秒死 4 人。
    任一成员喊的撤（party._retreat 未过期，或 party._retreat_last 在 P904_HOLD_S 秒内）且我离撤退点 >25 码就算撤退令有效。
    只用来挡协助 / 拉仇恨；自保（_strong_selfsave）不看它。出错当作无撤退令。"""
    try:
        if party is None:
            return False
        rt = getattr(party, "_retreat", None)
        if not rt:
            return False
        now = time.time()
        last = getattr(party, "_retreat_last", None)
        if not (now < rt[0] or (last and now - last[0] <= P904_HOLD_S)):
            return False
        p = m.pos
        if p and dist((p[0], p[1]), (rt[1], rt[2])) <= 25:
            return False
        return True
    except Exception:   # noqa: BLE001
        return False


def peel(m, party, eid, ents):
    """战斗中：输出职业看到有危险的治疗 / 远程队友被怪打、坦克没在管，就换去打那只怪。返回新目标 id 或 None。"""
    if party is None or len(party.members) < 2:
        return None
    # P657：01:41 撤退令有效期内 a2 / a3 仍「坦克没管住，换过去打它」9 次，撤退被切目标盖掉
    if retreat_active(m):
        _log_every(m, "p657peel", 20, f"[P657] 撤退令有效（{retreat_source(m)}），不换目标去打别的怪")
        return None
    if party_retreat_active(m, party):     # P904：队长喊的全队撤也算
        _log_every(m, "p904peel", 20, "[P904] 全队撤退令有效，不换目标去打别的怪")
        return None
    if _res_sick(m):
        return None                    # P347：复活虚弱期不换目标去帮忙
    _sw = swarm_active(m, party)       # P836：怪群刚判「全队打不过」，不换目标去别人身边打
    if _sw:
        _log_every(m, "p836peel", 20, f"[P836] 怪群刚判打不过（{_sw}），不换目标去打别的怪")
        return None
    roles = _roles(party)
    me = roles.get(m.name)
    if me in ("tank", "healer"):
        return None                    # 坦克走 tank_guard，治疗走 heal_party
    cur = next((e for e in ents if e["id"] == eid), None)
    if cur and (cur.get("hp") or {}).get("pct", 100) < FINISH_PCT:
        return None                    # 手上这只快死了，先打完
    w = scan(m, party, ents)
    now = time.time()
    best = None
    for e, x in w["threats"]:
        if e["id"] == eid or x is m or not _victim_ok(x) or _skip(party, e):
            continue
        if roles.get(x.name) == "tank":
            continue
        sc, why = w["danger"].get(x.name, (0, ""))
        if sc < 2:
            continue
        if now - _ST["peel_t"].get(e["id"], 0) < PEEL_GAP:
            continue
        k = (sc, -e.get("distance", 99))
        if best is None or k > best[0]:
            best = (k, e, x, why)
    if not best:
        return None
    _, e, x, why = best
    _ST["peel_t"][e["id"]] = now
    log(m.a, f"[观察] {e['name']} 在打 {x.name}（{why}），坦克没管住，换过去打它")
    return e["id"]


# ---------------- 施法前先走近 ----------------

def approach(m, name, target):
    """目标在法术射程外就先走近再放。返回 True 表示已在射程内（或无法判断），False 表示走不近。"""
    if not target or getattr(m, "_fighting_move_lock", False):
        return True
    try:
        sp = m.spell(name) or {}
    except Exception:   # noqa: BLE001
        return True
    rng = sp.get("range") or 0
    if not rng or rng >= 100:
        return True                    # 自身法术 / 无射程限制
    seen = getattr(m, "_seen", None)
    if not seen or time.time() - seen[0] > 4:
        return True
    e = seen[1].get(str(target)) or seen[1].get(target)
    if not e or not e.get("pos"):
        return True
    st = m.__dict__.get("st") or {}
    if st.get("flying") or (st.get("life") or {}).get("state", "alive") != "alive":
        return True
    try:
        me = m.pos
    except Exception:   # noqa: BLE001
        return True
    tp = e["pos"]
    d = dist(me, tp)
    # P247：20:32:36 牧师为给 76 码外的队友放盾先走近（approach 循环最多 APPROACH_S 秒），自己 29% 被 4 只怪围着，
    # 20:32:46 才触发 P166 自保，20:32:55 才给自己放盾并死亡。自己 <40% 且被 ≥2 只怪攻击时，不走去别人身边放
    try:
        _hp = st.get("hp_pct")
        _na = len([x for x in (st.get("attacker_details") or []) if isinstance(x, dict)])
        if _hp is not None and 0 < _hp < 40 and _na >= 2 and d > rng + 1 and name in ("Power Word: Shield", "Renew", "Flash Heal", "Heal", "Lesser Heal", "Holy Light", "Flash of Light", "Healing Touch", "Regrowth", "Healing Wave", "Lesser Healing Wave"):
            _log_every(m, f"p247:{name}", 30, f"[P247] 自己 {_hp}% 被 {_na} 只怪攻击，不走去别人身边放 {name}")
            return False
    except Exception:   # noqa: BLE001
        pass    # 和 classes.pick_spell 一样留 1 码容差；近战技能（射程 ≤5）贴怪由战斗循环的走位负责，只在 8 码外才走近
    if d <= rng + 1 or (rng <= 5 and d <= 8):
        return True
    if d > rng + APPROACH_MAX:
        return True                    # 太远：不在这里走，交给原来的走位 / 追队
    # P623：撤退令有效期内（_no_attack_until / _retreat_goal 未过期）不主动走向怪（13:52:32 撤退中「先走近再放」走向野猪被打死）
    try:
        _a = m.a
        _now = time.time()
        _rg = getattr(_a, "_retreat_goal", None)
        if _now < getattr(_a, "_no_attack_until", 0) or (_rg and _now < _rg[0]):
            _log_every(m, "p623appr", 20, f"[P623] 撤退令有效，不走近 {e.get('name')} 放 {name}")
            return False
    except Exception:   # noqa: BLE001
        pass
    # P964：22:18:29 / 22:25:08 虚弱期（−75% 属性）的队长 / 队员「先走近再放」Holy Light，走向怪后被打死。虚弱期且身上没怪（40 码内无攻击者）时
    # 不走近，只放射程内的治疗；期限＝虚弱结束（_res_sick_until）；被怪盯上时照旧走近
    try:
        if _res_sick(m) and not [a for a in (st.get("attacker_details") or []) if isinstance(a, dict) and (a.get("distance") or 99) <= 40]:
            _log_every(m, "p964appr", 30, f"[P964] 复活虚弱期身上没怪，不走近 {e.get('name')} 放 {name}（{round(d, 1)} 码 > 射程 {rng}）")
            return False
    except Exception:   # noqa: BLE001
        pass
    want = max(rng - 3, 2.5)
    t0 = time.time()
    _log_every(m, f"appr:{name}", 30, f"[观察] {name} 射程 {rng} 码，{e.get('name')} 在 {round(d, 1)} 码外，先走近再放")
    # 读条中的走位会被 _call_diag 挡住，这里一般在读条外调用
    if getattr(m, "_following", False):
        try:
            m.a.call("stop_follow")
        except Exception:   # noqa: BLE001
            pass
        m._following = False
    last = None
    while time.time() - t0 < APPROACH_S:
        try:
            ents = m.look(limit=40)
        except Exception:   # noqa: BLE001
            break
        e2 = next((x for x in ents if str(x.get("id")) == str(target)), None)
        if e2 is None or not e2.get("alive", True):
            return False
        d = e2.get("distance", 99)
        if d <= rng - 0.5:
            return True
        tp = e2["pos"]
        me = m.pos
        k = max(0.0, (d - want) / max(d, 0.1))
        gx, gy, gz = me[0] + (tp[0] - me[0]) * k, me[1] + (tp[1] - me[1]) * k, tp[2]
        if last is None or time.time() - last > 1.2:
            m.a.call("move_to", x=gx, y=gy, z=gz)
            last = time.time()
        time.sleep(0.35)
        try:
            m.status()
        except Exception:   # noqa: BLE001
            pass
    try:
        ents = m.look(limit=40)
        e2 = next((x for x in ents if str(x.get("id")) == str(target)), None)
        return bool(e2) and e2.get("distance", 99) <= rng + 0.5
    except Exception:   # noqa: BLE001
        return False
