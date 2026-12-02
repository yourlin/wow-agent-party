"""只读自检：用 stdio 启动 wowhead MCP，列工具，搜一次 classic 任务。"""
import json
import os
import subprocess

env = dict(os.environ, WOWHEAD_EDITION="classic")
env["PATH"] = "/home/ec2-user/.local/bin:" + env.get("PATH", "")
p = subprocess.Popen(["/home/ec2-user/.local/bin/npx", "-y", "github:miyankooo/wowhead-mcp#semver:^1"],
                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)


def rpc(i, method, params=None):
    p.stdin.write(json.dumps({"jsonrpc": "2.0", "id": i, "method": method, "params": params or {}}) + "\n")
    p.stdin.flush()
    while True:
        line = p.stdout.readline()
        if not line:
            return None
        d = json.loads(line)
        if d.get("id") == i:
            return d


print(rpc(1, "initialize", {"protocolVersion": "2024-11-05", "capabilities": {},
                             "clientInfo": {"name": "check", "version": "0"}}).get("result", {}).get("serverInfo"))
p.stdin.write(json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n")
p.stdin.flush()
print([t["name"] for t in rpc(2, "tools/list")["result"]["tools"]])
r = rpc(3, "tools/call", {"name": "search", "arguments": {"query": "Search for Incendicite"}})
print(json.dumps(r.get("result"), ensure_ascii=False)[:600])
p.kill()
