"""只读：打印游戏 MCP 某几个工具的完整说明和参数。用法：tool_desc.py board_transport leave_transport look"""
import json
import os
import sys
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bot"))
import mcp  # noqa: E402

body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}}).encode()
req = urllib.request.Request(mcp.URL, data=body, headers={"Authorization": f"Bearer {mcp.TOKENS[1]}",
                                                         "X-Client-Id": "linyesh-agent-1", "content-type": "application/json"})
tools = {t["name"]: t for t in json.load(urllib.request.urlopen(req, timeout=60))["result"]["tools"]}
for n in sys.argv[1:]:
    t = tools.get(n)
    if not t:
        print(n, "没有这个工具")
        continue
    print("=====", n)
    print(t.get("description"))
    print(json.dumps((t.get("inputSchema") or {}).get("properties"), ensure_ascii=False))
