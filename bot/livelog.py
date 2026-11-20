"""Live action feed for the dashboard: every action-type API call each character makes
(cast / attack / move / loot / buy ...), turned into one short Chinese line.

brain._counted_call calls note() after each API call. A background thread writes the newest
lines per character to dashboard/live.json once a second; serve.py serves it as /live.json
and the 小队总览 cards poll it every second. Only names, coordinates and results go in the
file (no tokens).
"""
import collections
import json
import os
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), "dashboard", "live.json")
KEEP = 30            # lines kept per character in memory (the page shows the newest 10)

# module state survives hot reloads (brain re-imports this module)
_S = globals().get("_S") or {"lines": collections.defaultdict(lambda: collections.deque(maxlen=KEEP)),
                             "spell": {}, "ent": {}, "item": {}, "quest": {}, "dirty": False,
                             "lock": threading.Lock(), "thread": None}

MOVE = {"move_to", "follow", "stop_follow", "face", "fly"}
SKIP = {"status", "look", "events", "inventory", "equipment", "spellbook", "path_plan", "quest_log",
        "quest_detail", "item_info", "skills", "party", "server_info", "list_goods", "talents",
        "trade_status", "check_mail", "flight_map", "friends", "who", "auction_browse", "inspect", "bank"}


def _remember(tool, res):
    if not isinstance(res, (dict, list)):
        return
    if tool == "spellbook":
        for s in (res.get("spells") if isinstance(res, dict) else res) or []:
            if isinstance(s, dict) and s.get("id") is not None:
                _S["spell"][s["id"]] = s.get("name")
    elif tool == "look" and isinstance(res, dict):
        for e in (res.get("entities") or []) + (res.get("transports") or []):
            if isinstance(e, dict) and e.get("id") is not None:
                _S["ent"][str(e["id"])] = e.get("name")
        if len(_S["ent"]) > 5000:
            _S["ent"].clear()
    elif tool == "inventory" and isinstance(res, dict):
        for i in res.get("items") or []:
            if isinstance(i, dict) and i.get("id") is not None:
                _S["item"][str(i["id"])] = i.get("name")
    elif tool == "quest_log" and isinstance(res, dict):
        for q in res.get("quests") or []:
            if isinstance(q, dict) and q.get("id") is not None:
                _S["quest"][str(q["id"])] = q.get("title")


def _ent(v):
    return _S["ent"].get(str(v)) or (f"#{str(v)[-4:]}" if v else "")


def _item(v):
    return _S["item"].get(str(v)) or str(v)


def _err(res):
    if isinstance(res, dict) and res.get("error"):
        e = res["error"]
        if isinstance(e, dict):
            e = e.get("error") or e
        return str(e)[:60]
    return None


def describe(tool, a):
    t = a.get("target")
    if tool == "cast":
        sp = _S["spell"].get(a.get("spell")) or a.get("spell")
        return f"施放 {sp}" + (f" → {_ent(t)}" if t else "")
    if tool == "attack":
        return f"普攻 {_ent(t)}"
    if tool == "stop_attack":
        return "停止攻击"
    if tool == "move_to":
        return f"移动 → ({round(a.get('x') or 0)}, {round(a.get('y') or 0)})"
    if tool == "follow":
        return f"跟随 {_ent(t)}"
    if tool == "stop_follow":
        return "停止跟随"
    if tool == "face":
        return "转身"
    if tool == "target":
        return f"选中 {_ent(t)}"
    if tool == "use_item":
        return f"使用 {_item(a.get('item'))}" + (f" → {_ent(t)}" if t else "")
    if tool == "loot":
        return "拾取" + (f" {_ent(t)}" if t else "")
    if tool == "gather":
        return f"采集 {_ent(t)}"
    if tool == "use_object":
        return f"使用物体 {_ent(t)}"
    if tool == "interact":
        return f"对话 {_ent(t)}"
    if tool == "accept_quest":
        return f"接任务 {_S['quest'].get(str(a.get('quest'))) or a.get('quest')}"
    if tool == "complete_quest":
        return f"交任务 {_S['quest'].get(str(a.get('quest'))) or a.get('quest')}"
    if tool == "abandon_quest":
        return f"放弃任务 {a.get('quest')}"
    if tool == "buy":
        return f"购买 {_item(a.get('item'))}×{a.get('count') or 1}"
    if tool in ("sell", "batch_sell"):
        return "出售" + (f" {_item(a.get('item'))}" if a.get("item") else "一批物品")
    if tool == "equip":
        return f"装备 {_item(a.get('item'))}"
    if tool == "train":
        return "学习技能"
    if tool == "learn_talent":
        return f"学天赋 {a.get('talent') or ''}".strip()
    if tool == "craft":
        return f"制作 {_S['spell'].get(a.get('recipe')) or a.get('recipe') or a.get('spell') or ''}".strip()
    if tool == "fly":
        return f"飞行 → {a.get('to') or a.get('destination') or ''}".strip()
    if tool in ("deposit", "withdraw"):
        return ("存入 " if tool == "deposit" else "取出 ") + _item(a.get("item"))
    if tool == "repair":
        return "修理装备"
    if tool == "set_stance":
        return f"切换姿态 {a.get('stance')}"
    if tool == "release_spirit":
        return "释放灵魂"
    if tool in ("reclaim_corpse", "resurrect_at_spirit_healer", "accept_resurrect"):
        return "复活"
    if tool in ("board_transport", "leave_transport"):
        return "上车 / 上船" if tool == "board_transport" else "下车 / 下船"
    if tool.startswith("trade_"):
        return {"trade_offer_item": "交易：放物品", "trade_offer_gold": "交易：放金币",
                "trade_accept": "交易：确认", "trade_cancel": "交易：取消"}.get(tool, tool)
    if tool in ("send_mail", "take_mail"):
        return "寄信" if tool == "send_mail" else "收邮件"
    if tool in ("say", "party_chat", "whisper", "emote"):
        return f"说话：{str(a.get('text') or a.get('message') or a.get('name') or '')[:24]}"
    return tool


def note(n, tool, args, res):
    try:
        _remember(tool, res)
        if tool in SKIP:
            return
        txt = describe(tool, args or {})
        err = _err(res)
        now = time.time()
        with _S["lock"]:
            dq = _S["lines"][n]
            last = dq[-1] if dq else None
            # 同一动作连续重复（每秒一次的 move_to / attack）合并成一条，带次数
            if last and last["t0"] == txt and not err and not last.get("err") and now - last["ts"] < 15:
                last["ts"], last["n"] = now, last["n"] + 1
            else:
                dq.append({"ts": now, "t0": txt, "n": 1, "err": err, "move": tool in MOVE})
            _S["dirty"] = True
        _ensure_thread()
    except Exception:   # noqa: BLE001 — the feed must never break the bot
        pass


def _flush():
    with _S["lock"]:
        if not _S["dirty"]:
            return
        _S["dirty"] = False
        out = {str(n): [[round(x["ts"], 1), x["t0"] + (f" ×{x['n']}" if x["n"] > 1 else ""), x["err"]]
                        for x in list(dq)[-10:]] for n, dq in _S["lines"].items()}
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"ts": round(time.time(), 1), "agents": out}, f, ensure_ascii=False)
    os.replace(tmp, OUT)


def _loop():
    while True:
        time.sleep(1)
        try:
            _flush()
        except Exception:   # noqa: BLE001
            pass


def _ensure_thread():
    th = _S.get("thread")
    if th is None or not th.is_alive():
        th = threading.Thread(target=_loop, daemon=True, name="livelog")
        _S["thread"] = th
        th.start()
