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


class Agent:
    def __init__(self, n):
        self.n = n

    def call(self, tool, **args):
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
        return out
