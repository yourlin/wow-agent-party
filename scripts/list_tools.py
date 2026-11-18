"""列出游戏 MCP 服务器提供的工具名（只读，用 bot/mcp.py 的配置，不打印令牌）。

用法：python scripts/list_tools.py [agent#] [关键词]
"""
import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "bot"))
import mcp  # noqa: E402

n = int(sys.argv[1]) if len(sys.argv) > 1 else 3
kw = sys.argv[2].lower() if len(sys.argv) > 2 else ""
body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}).encode()
req = urllib.request.Request(mcp.URL, data=body, headers={
    "Authorization": f"Bearer {mcp.TOKENS[n]}",
    "X-Client-Id": f"linyesh-agent-{n}",
    "content-type": "application/json",
})
with urllib.request.urlopen(req, timeout=60) as r:
    tools = json.load(r)["result"]["tools"]
print(len(tools))
for t in tools:
    if kw in t["name"].lower() or kw in (t.get("description") or "").lower():
        print(t["name"], "-", (t.get("description") or "")[:160].replace("\n", " "))
