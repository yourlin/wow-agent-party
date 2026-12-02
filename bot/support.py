"""Party support: auras, buffs, conjured food/water, leader-driven gear distribution."""
import time

import classes as C
import items as I
from actions import trade
from lib import log
from mcp import PROF_TOOLS as _PROF_TOOLS

_LOG_T = {}


def log_every(a, key, secs, msg):
    """Same message key at most once per `secs` seconds."""
    k = (getattr(a, "n", id(a)), key)
    if time.time() - _LOG_T.get(k, 0) >= secs:
        _LOG_T[k] = time.time()
        log(a, msg)


def own_auras(m):
    return {a.get("name") if isinstance(a, dict) else str(a) for a in m.st.get("auras", [])}


def keep_aura(m):
    """Paladin: keep an aura up at all times."""
    for aura in C.AURAS.get(m.cls, []):
        if m.spell(aura):
            if aura not in own_auras(m):
                m.cast(aura)
                log(m.a, "aura on:", aura)
            return


def buff_party(m, party):
    """Cast this member's useful buffs on whoever benefits (no Int on warriors/rogues)."""
    if time.time() - m.last_buff < 45 or m.st.get("combat"):
        return
    # 吃喝时角色是坐着的，这时施法一律失败（code 62 "You must be standing"），等吃完再上 buff
    if own_auras(m) & {"Food", "Drink", "Food & Drink"}:
        return
    m.last_buff = time.time()
    info = m.a.call("party")
    members = {x["name"]: x for x in (info.get("members", []) if isinstance(info, dict) else [])}
    pw = m.st.get("power", {})
    if pw.get("type") == "mana" and pw.get("pct", 100) < 50:
        return
    if pw.get("type") == "rage" and (pw.get("cur") or pw.get("value") or 0) < 10:
        return      # 第 36 轮小问题：战士脱战等人时怒气 0，每 45 秒放一次 Battle Shout（要 10 怒气）
    for spell, who in C.BUFFS.get(m.cls, []):
        if not m.spell(spell):
            continue
        if who == "self":
            if spell not in own_auras(m):
                m.cast(spell)
                log(m.a, "buff self:", spell)
            continue
        for other in party.members:
            if not C.wants_buff(other.cls, who):
                continue
            pm = members.get(other.name, {})
            auras = {a.get("name") for a in pm.get("auras", []) if isinstance(a, dict)}
            # paladins: one blessing per target from us — skip if any of our blessings is on
            if m.cls == "paladin" and any(a and a.startswith("Blessing of") for a in auras):
                continue
            if spell in auras:
                continue
            if other is m:
                ok = m.cast(spell)
            else:
                if not pm.get("id"):
                    continue
                ok = m.cast(spell, pm["id"])
            if ok:
                log(m.a, f"buff {other.name}: {spell}")
                time.sleep(1.6)


def count_items(m, words):
    return sum(i["count"] for i in m.bag_items()["items"] if any(w in i["name"] for w in words))


def conjure_and_share(m, party):
    """Mage: conjure water/food and hand it out to teammates who are short."""
    if m.cls != "mage" or m.st.get("combat"):
        return
    if time.time() - getattr(m, "last_conjure", 0) < 150:
        return
    m.last_conjure = time.time()
    have = m.bag_items()["items"]
    stock = {"Conjure Water": sum(i["count"] for i in have if i["name"].startswith("Conjured") and "Water" in i["name"]),
             "Conjure Food": sum(i["count"] for i in have if i["name"].startswith("Conjured") and "Water" not in i["name"])}
    for spell in C.CONJURE["mage"]:
        if stock.get(spell, 0) >= 20:
            continue                          # enough already (more just fails with code 119)
        if m.spell(spell):
            for _ in range(2):
                if m.cast(spell):
                    time.sleep(3.5)
    inv = m.bag_items()["items"]
    water = [i for i in inv if i["name"].startswith("Conjured") and "Water" in i["name"]]
    food = [i for i in inv if i["name"].startswith("Conjured") and "Water" not in i["name"]]
    for other in party.members:
        if other is m:
            continue
        give = []
        try:                                  # P211：读队友背包读超时（TimeoutError）当作状态未知，下一轮再分
            if other.cls in C.MANA_CLASSES and water and count_items(other, C.DRINK_WORDS) < 6:
                give.append(water[0]["id"])
            if food and count_items(other, C.FOOD_WORDS) < 6:
                give.append(food[0]["id"])
        except TimeoutError:
            continue
        if give:
            trade(m, other, give)


DIST_BUDGET_S = 45     # 分装备整件事最多这么久（读背包 / 找人 / 交易）；超了就放弃，下次再分


def distribute_gear(leader, party):
    """Leader decides who gets each piece of equipment found in anyone's bags.

    Upgrade for someone → that member (primary armor type first, biggest gain next).
    Nobody can use it → whoever has the most free bag space."""
    # 用户 2026-11-23「为啥一直在发呆，一个人被围攻，其他人没有帮助打怪」：14:41:32–14:46:07 队长分装备停了全队 212 秒
    # （历史上最长 495 秒），期间 Linyeshthree 被 Redridge 豺狼人围攻，被接管的队员不出手，5 分钟内 3 人死亡。
    # 分装备是小事：有人在战斗 / 被攻击就不分；整件事最多 DIST_BUDGET_S 秒；队员正忙（锁拿不到）就放弃，不等他打完
    if any(x.st.get("combat") or x.st.get("attacker_details") for x in party.members):
        log_every(leader.a, "gear_busy", 120, "[分配] 有人在战斗 / 被攻击，先不分装备")
        return
    t_dist0 = time.time()
    snap = []
    for m in party.members:
        if not m.lock.acquire(timeout=2):
            log_every(leader.a, "gear_lockbusy", 120, f"[分配] {m.name} 正忙（在战斗或办事），先不分装备")
            return
        try:
            inv = m.bag_items()
            m.status()
            snap.append({"m": m, "agent": m.a, "cls": m.cls, "level": m.level,
                         "equipment": m.a.call("equipment"), "free": inv.get("slots_free", 0),
                         "items": inv.get("items", [])})
        finally:
            m.lock.release()
        if time.time() - t_dist0 > DIST_BUDGET_S:
            log_every(leader.a, "gear_budget", 120, f"[分配] 读背包就用了 {round(time.time() - t_dist0)} 秒（接口慢），先不分装备")
            return
    if any(s["m"].st.get("swimming") for s in snap):
        log(leader.a, "[分配] 有人在水里，上岸后再分配")   # P54：11:37–11:38 在水里交易两次，圣骑士溺水
        return
    tried = party.__dict__.setdefault("_dist_tried", {})
    now = time.time()
    for holder in snap:
        for it in holder["items"]:
            inf = I.info(leader.a, it["id"])
            if not I.is_equipment(inf) or I.is_bound(holder["m"].name, it["id"], inf) or inf.get("stackable"):
                continue   # soulbound can't be traded; stackable thrown = consumable
            if str(it["id"]) in _PROF_TOOLS or it.get("name") in _PROF_TOOLS.values():
                continue   # P49：专业工具（矿锄、剥皮刀、铁匠锤）留在买它的人包里，不按背包空间分给别人
            worn_ids = {v.get("id") for v in holder["equipment"].get("slots", {}).values()}
            if it["id"] in worn_ids:
                continue   # spare copy of what the holder already wears
            if it["id"] in party.assigned.get(holder["m"].name, set()):
                continue
            rec, why = I.pick_recipient(snap, inf)
            if rec is holder:
                if why != "space":
                    party.assigned.setdefault(holder["m"].name, set()).add(it["id"])
                if why == "fit":
                    try:
                        import brain as _B
                        _cw = _B._CANT_WEAR
                    except Exception:   # noqa: BLE001
                        _cw = {}
                    if (holder["m"].name, it["id"]) in _cw:
                        continue        # 2026-11-26：穿不上（缺熟练度等）的不再每次「自己装备」，清包时卖掉
                    r = holder["m"].a.call("equip", item=it["id"])
                    err = str(r.get("error")) if isinstance(r, dict) and r.get("error") else ""
                    if err:
                        _cw[(holder["m"].name, it["id"])] = "缺少熟练度" if "proficiency" in err else err[:40]
                        try:
                            _B._save_cant_wear()
                        except Exception:   # noqa: BLE001
                            pass
                        log(leader.a, f"[分配] {it['name']} {holder['m'].name} 穿不上（{err[:60]}），记下不再分给他")
                        continue
                    if inf.get("bind") == "on_equip":
                        I.mark_bound(holder["m"].name, it["id"])
                    log(leader.a, f"[分配] {it['name']} → {holder['m'].name} 自己装备")
                elif why == "soon":
                    log_every(leader.a, f"gear_soon:{holder['m'].name}:{it['id']}", 3600,
                              f"[分配] {it['name']} 需要 {inf.get('required_level')} 级，{holder['m'].name} 先留着，升级后穿上")
                continue   # space：不标记已分配，队友升级或换装后下次重新判断
            if why == "space" and rec["free"] - holder["free"] < 3:
                continue
            if why == "space" and (inf.get("quality_id") or 1) <= 1:
                continue   # 用户 2026-11-20「这群人在等啥」：没人穿的白装反正要卖，不为腾格子交易（每笔约 11 秒，全队等着）
            if why == "space" and I.reserved(it["id"]):
                continue   # 小问题（第 30 轮）：留给另一队顺路寄的装备，不按背包空间分给别人
            if time.time() - t_dist0 > DIST_BUDGET_S:
                log_every(leader.a, "gear_budget2", 120, f"[分配] 已用 {round(time.time() - t_dist0)} 秒，剩下的下次再分")
                return
            key = (holder["m"].name, it["id"], rec["m"].name)
            if now - tried.get(key, 0) < 600:
                continue   # P54：同一件物品 10 分钟内只分配一次（交易失败也不马上重试）
            bad = party.__dict__.setdefault("_untradable", {})
            if bad.get((holder["m"].name, it["id"]), 0) >= 2:
                continue   # P71：同一件交易失败 2 次（穿过已绑定，服务器回 cannot be traded）就不再分配
            # P160/P161：任何人被怪攻击就停止分配（06:08–06:10 法师交易期间 0 战斗动作，被 Runt 从 54% 打死）
            under_attack = []
            for s in snap:
                try:
                    s["m"].status()
                except Exception:   # noqa: BLE001
                    continue
                if (s["m"].st.get("life") or {}).get("state") == "alive" and s["m"].st.get("attacker_details"):
                    under_attack.append(s["m"].name)
            if under_attack:
                log_every(leader.a, "gear_attacked", 60, f"[分配] {', '.join(under_attack)} 正被攻击，停止分装备先应战")
                return
            tried[key] = now
            log(leader.a, f"[分配] {it['name']} ({why}) {holder['m'].name} → {rec['m'].name}")
            before = sum(1 for i in holder["items"] if i.get("id") == it["id"])
            moved = trade(holder["m"], rec["m"], [it["id"]])
            silent_fail = False
            if moved and sum(1 for i in holder["m"].bag_items().get("items", []) if i.get("id") == it["id"]) >= before:
                moved = False   # P71：交易窗口正常关闭但物品没过去（已绑定），trade() 仍返回 OK
                silent_fail = True
            if not moved:
                n = bad[(holder["m"].name, it["id"])] = bad.get((holder["m"].name, it["id"]), 0) + 1
                if silent_fail:
                    # P161：窗口正常关闭但物品没过去 = 服务器回 cannot be traded (soulbound)，第一次就记已绑定，
                    # 不再等第 2 次（05:56 第 1 次失败后 06:09 又试第 2 次，4 件各 11 秒、全队停 56 秒）
                    n = max(n, 2)
                    bad[(holder["m"].name, it["id"])] = n
                if n >= 2:
                    I.mark_bound(holder["m"].name, it["id"])   # 用不到的话 junk_ids 会卖掉
                    log(leader.a, f"[分配] {it['name']} 交易连续失败 {n} 次（多半已绑定），{holder['m'].name} 留着，不再分配")
            else:
                if why != "space":
                    party.assigned.setdefault(rec["m"].name, set()).add(it["id"])
                if why == "fit":
                    rec["m"].a.call("equip", item=it["id"])
                    if inf.get("bind") == "on_equip":
                        I.mark_bound(rec["m"].name, it["id"])
                rec["free"] -= 1
                holder["free"] += 1


def share_consumables(leader, party):
    """队内分配战利品里的食物和水：多的给少的；水只给用法力的职业。"""
    from actions import trade
    stock = {}
    for m in party.members:
        items = m.bag_items()["items"]
        food = [i for i in items if any(w in i["name"] for w in C.FOOD_WORDS)]
        drink = [i for i in items if any(w in i["name"] for w in C.DRINK_WORDS)]
        stock[m.name] = {"m": m, "food": food, "drink": drink}

    def total(lst):
        return sum(i["count"] for i in lst)

    for kind in ("drink", "food"):
        needers = [s for s in stock.values() if total(s[kind]) < 5 and
                   (kind == "food" or s["m"].cls in C.MANA_CLASSES)]
        for need in needers:
            # donors: non-mana users give away all their water; others keep at least 8
            def spare(s):
                keep = 0 if (kind == "drink" and s["m"].cls not in C.MANA_CLASSES) else 8
                return total(s[kind]) - keep
            donors = [s for s in stock.values() if s is not need and s[kind] and spare(s) > 0]
            if not donors:
                continue
            d = max(donors, key=spare)
            # hand over the stack that best fits the surplus
            stack = min((i for i in d[kind] if i["count"] <= spare(d)), key=lambda i: -i["count"],
                        default=None)
            if not stack:
                continue
            log(leader.a, f"[分配补给] {stack['name']} x{stack['count']} {d['m'].name} → {need['m'].name}")
            if trade(d["m"], need["m"], [stack["id"]]):
                d[kind].remove(stack)
                need[kind].append(stack)
