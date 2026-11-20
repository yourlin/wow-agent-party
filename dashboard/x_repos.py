"""Game-server repos (cmangos-mcp adapter, cmangos-agentic core) vs the live server, for the page footer.

The live server reports one number, server_info.api_version (bot/server_version.json, written by the bot), and
it labels the whole stack: both repos put the same "api 0.0.1.00NNNN" in the commit that bumps it
(cmangos-mcp VERSION_LOG.md). So per repo: its newest api version on the default branch, how many versions the
live server is behind, and the commits after the one that carries the live version — the ones tagged with a
higher version are certainly not deployed; untagged ones after it may or may not be.

Read-only `gh api` reads of the two public repos, at most every 10 minutes in a background thread, kept in memory.
"""
import json
import os
import re
import subprocess
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER_VER = os.path.join(os.path.dirname(HERE), "bot", "server_version.json")
REPOS = [("mcp", "DamonDeng/cmangos-mcp", "main"), ("agentic", "DamonDeng/cmangos-agentic", "master")]
REFRESH_S = 600
PER_PAGE = 60
MAX_LIST = 25
_VER = re.compile(r"\bapi\s+(?:0\.0\.1\.)?(\d{6})\b|\b0\.0\.1\.(\d{6})\b")

_lock = threading.Lock()
_busy = {"on": False}
_state = {}


def _gh(path):
    r = subprocess.run(["gh", "api", path], capture_output=True, text=True, timeout=30)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout).strip()[:160] or f"gh api {path} failed")
    return json.loads(r.stdout)


def _ver(msg):
    m = _VER.search(msg or "")
    return int(m.group(1) or m.group(2)) if m else None


def _fetch():
    try:
        out = {}
        for key, repo, branch in REPOS:
            cs = _gh(f"repos/{repo}/commits?sha={branch}&per_page={PER_PAGE}")
            items = []
            for c in cs:
                first = c["commit"]["message"].split("\n")[0]
                items.append({"sha": c["sha"][:7], "at": c["commit"]["committer"]["date"], "t": first[:140],
                              "v": _ver(c["commit"]["message"])})
            out[key] = {"repo": repo, "branch": branch, "commits": items}
        with _lock:
            _state.update(out, checked=time.time())
            _state.pop("err", None)
    except Exception as e:  # noqa: BLE001
        with _lock:
            _state.update(checked=time.time(), err=f"{type(e).__name__}: {str(e)[:160]}")
    finally:
        _busy["on"] = False


def collect(data):
    now = time.time()
    with _lock:
        if now - (_state.get("checked") or 0) >= REFRESH_S and not _busy["on"]:
            _busy["on"] = True
            threading.Thread(target=_fetch, daemon=True).start()
        s = json.loads(json.dumps(_state))
    try:
        live_s = json.load(open(SERVER_VER, encoding="utf-8")).get("api_version")
    except (OSError, ValueError):
        live_s = None
    m = re.search(r"(\d+)\s*$", live_s or "")
    live = int(m.group(1)) if m else None
    res = {"checked": s.get("checked"), "err": s.get("err"), "server": live_s, "repos": []}
    for key, repo, branch in REPOS:
        r = s.get(key)
        if not r:
            res["repos"].append({"key": key, "repo": repo, "branch": branch})
            continue
        cs = r["commits"]
        top = next((c["v"] for c in cs if c["v"]), None)
        # commits after the newest one that carries a version <= live (that one is deployed)
        cut = next((i for i, c in enumerate(cs) if c["v"] is not None and live is not None and c["v"] <= live), None)
        newer = cs[:cut] if cut is not None else []
        for c in newer:
            c["state"] = "pending" if c["v"] is not None and live is not None and c["v"] > live else "maybe"
        res["repos"].append({"key": key, "repo": repo, "branch": branch, "head": cs[0] if cs else None,
                             "top": top, "behind": len({c["v"] for c in cs if c["v"] and live is not None and c["v"] > live})
                             if live is not None else None,
                             "deployed": cs[cut] if cut is not None else None, "newer": newer[:MAX_LIST],
                             "newer_n": len(newer)})
    return res
