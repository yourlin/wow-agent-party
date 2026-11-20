"""Minimal MCP client for the workshop WoW API."""
import json
import os
import random
import urllib.request

def _load_env():
    """Secrets live in <repo>/.env (never committed); real environment variables win."""
    env = {}
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    try:
        with open(path, encoding="utf-8") as f:
            for ln in f:
                ln = ln.strip()
                if ln and not ln.startswith("#") and "=" in ln:
                    k, v = ln.split("=", 1)
                    env[k.strip()] = v.strip()
    except OSError:
        pass
    env.update({k: v for k, v in os.environ.items() if k.startswith(("WOW_", "BENILLA_"))})
    return env


_ENV = _load_env()
URL = _ENV.get("WOW_MCP_URL", "https://wow.agentnumber47.com/wowapi")
TOKENS = {n: _ENV.get(f"WOW_MCP_TOKEN_{n}", "") for n in range(1, 6)}
# 旁白模块（bot/narrate.py）。只有 bot/run.py 会挂上；看板、脚本等其他进程用本模块时不说话
_narrate = None

PROF_TOOLS = {"2901": "Mining Pick", "7005": "Skinning Knife", "5956": "Blacksmith Hammer",
              "6256": "Fishing Pole"}


def _is_gear(agent, item_id):
    """item_info 的 class 是 weapon / armor 就算装备（背包是 container，粗线是 trade_goods，弹药是 projectile）。
    查不到物品信息时也当作装备拦下，宁可少买。"""
    if item_id is None:
        return False
    if str(item_id) in PROF_TOOLS or item_id in PROF_TOOLS.values():
        return False                               # 专业工具（矿锄、剥皮刀、铁匠锤、鱼竿）不算装备
    try:
        import items as _I
        inf = _I.info(agent, item_id)
        if not inf:                                # 缓存里存了一次失败的查询：绕过缓存再问一次
            r = Agent.call(agent, "item_info", item=item_id)
            inf = r if isinstance(r, dict) and r.get("ok") else None
    except Exception:   # noqa: BLE001
        return True
    return not inf or inf.get("class") in ("weapon", "armor")


class Agent:
    def __init__(self, n):
        self.n = n

    def call(self, tool, **args):
        if tool in ("move_to", "stop_follow") and getattr(self, "_follow_watch", False):
            # 诊断（临时）：长途跟随时谁给队员下了 move_to / stop_follow（会打断服务器跟随）
            import threading as _th
            import traceback
            stk = "".join(traceback.format_stack(limit=8)[:-1])
            try:
                from lib import log as _log
                _log(self, f"[诊断] 跟随中被 {tool} 打断（线程 {_th.current_thread().name}）：\n" + stk[-1500:])
            except Exception:   # noqa: BLE001
                pass
            self._follow_watch = False
        if tool == "buy" and _is_gear(self, args.get("item")):
            # 用户规定（2026-11-18）：不从商人那里买任何武器 / 护甲。所有买东西的路径（包括角色 agent
            # 改的 roles/*.py）最后都走这里，所以在这一层拦下
            return {"error": "blocked: 不从商人购买武器/护甲类装备（用户规定）"}
        if _narrate is not None:
            # 旁白（2026-11-20）：动作发出前先 /say 要做什么，后台线程发送，不等它
            try:
                _narrate.before(self, tool, args)
            except Exception:   # noqa: BLE001
                pass
        body = json.dumps({
            "jsonrpc": "2.0", "id": random.randint(1, 10**9), "method": "tools/call",
            "params": {"name": tool, "arguments": args},
        }).encode()
        req = urllib.request.Request(URL, data=body, headers={
            "Authorization": f"Bearer {TOKENS[self.n]}",
            "X-Client-Id": f"linyesh-agent-{self.n}",
            "content-type": "application/json",
        })
        with urllib.request.urlopen(req, timeout=60) as r:
            resp = json.load(r)
        if "error" in resp:
            raise RuntimeError(f"{tool}: {resp['error']}")
        res = resp["result"]
        if res.get("structuredContent") is not None:
            out = res["structuredContent"]
        else:
            text = res["content"][0]["text"] if res.get("content") else ""
            try:
                out = json.loads(text)
            except ValueError:
                out = text
        if res.get("isError"):
            return {"error": out}
        if _narrate is not None and tool in _narrate.LEARN:
            _narrate.learn(self, tool, out)
        return out
