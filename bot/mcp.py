"""Minimal MCP client for the workshop WoW API."""
import http.client
import json
import os
import random
import threading
import urllib.error
import urllib.parse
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
# 银行快照钩子（brain.py 挂上，热更新时会重挂）：fn(agent, tool, args, out)
_bank_hook = None

# 用户 2026-11-21「加快战斗出手」：原来每次调用都新开一个 HTTPS 连接（TLS 握手），status ≈350ms、look ≈450ms；
# 复用连接（keep-alive）实测都 ≈195ms。每个线程每个角色一条连接（http.client 连接不能跨线程共用），
# 连接断了（服务器关掉空闲连接、502 重启）就重连再发一次。非 2xx 照旧抛 urllib.error.HTTPError，
# 日志 / 看板里「HTTP Error 502: Bad Gateway」的识别不变
_U = urllib.parse.urlparse(URL)
_TL = threading.local()


def _conn(n, fresh=False):
    pool = _TL.__dict__.setdefault("c", {})
    c = pool.get(n)
    if c is None or fresh:
        if c is not None:
            try:
                c.close()
            except Exception:   # noqa: BLE001
                pass
        cls = http.client.HTTPSConnection if _U.scheme == "https" else http.client.HTTPConnection
        c = pool[n] = cls(_U.netloc, timeout=60)
    return c


def _post(n, body, headers):
    path = _U.path or "/"
    for attempt in (0, 1):
        c = _conn(n, fresh=attempt > 0)
        try:
            c.request("POST", path, body=body, headers=headers)
            r = c.getresponse()
            data = r.read()
        except (http.client.HTTPException, ConnectionError, OSError) as ex:
            # 复用的连接被对端关掉了：换新连接重发一次（只重试一次；第二次照样失败就抛出去）
            _conn(n, fresh=True)
            if attempt or isinstance(ex, TimeoutError):
                raise
            continue
        if r.status >= 400:
            raise urllib.error.HTTPError(URL, r.status, r.reason, r.headers, None)
        if (r.getheader("connection") or "").lower() == "close":
            _conn(n, fresh=True)
        return json.loads(data)

PROF_TOOLS = {"2901": "Mining Pick", "7005": "Skinning Knife", "5956": "Blacksmith Hammer",
              "6256": "Fishing Pole"}
CARRY_TOOLS = {"2901", "7005"}      # 采集工具：随身带，不存银行（用户 2026-11-21）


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
        if tool == "deposit" and str(args.get("item")) in CARRY_TOOLS:
            # 用户规定（2026-11-21）：剥皮刀、矿锄要随身带，不允许存银行（附魔棒等回城才用的可以存）
            return {"error": "blocked: 剥皮刀/矿锄必须随身携带，不存银行（用户规定）"}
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
        resp = _post(self.n, body, {
            "Authorization": f"Bearer {TOKENS[self.n]}",
            "X-Client-Id": f"linyesh-agent-{self.n}",
            "content-type": "application/json",
        })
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
        if tool in ("bank", "deposit", "withdraw") and _bank_hook is not None:
            # 用户 2026-11-21：银行内容不能随时查，每次打开仓库（存 / 取后的返回也算）都在本地记一份快照
            try:
                _bank_hook(self, tool, args, out)
            except Exception:   # noqa: BLE001
                pass
        return out
