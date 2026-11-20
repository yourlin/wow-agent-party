"""游戏服务器版本 vs GitHub main 版本，以及 change log（看板底部用）。

- 线上版本：poll.py 每轮把 server_info 的 api_version 传进 note_server()。
- main 版本和 change log：用 gh 读 DamonDeng/cmangos-mcp main 分支的 VERSION_LOG.md
  （api_version 标记整个服务端，核心 cmangos-agentic + 适配器 cmangos-mcp），每 10 分钟一次，
  后台线程拉取，不阻塞轮询。结果缓存在 serverver.json（不含任何凭证）。
"""
import json
import os
import re
import subprocess
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "serverver.json")
REPO = "DamonDeng/cmangos-mcp"
REFRESH_S = 600
MAX_ENTRIES = 12          # change log 最多带多少个版本
MAX_TEXT = 1200           # 每个版本正文最多多少字符

_lock = threading.Lock()
_fetching = False
try:
    _state = json.load(open(CACHE, encoding="utf-8"))
except Exception:  # noqa: BLE001
    _state = {}


def _vnum(v):
    """'0.0.1.001916' -> 1916（只比最后一段，VERSION_LOG 就是按它递增）。"""
    m = re.search(r"(\d+)\s*$", v or "")
    return int(m.group(1)) if m else None


def _parse(md):
    out = []
    for m in re.finditer(r"^## (\S+) — (\S+)\n(.*?)(?=^## |\Z)", md, re.S | re.M):
        body = m.group(3).strip()
        # 每个版本的条目标题：加粗的那一句，取出来做摘要
        heads = [re.sub(r"\s+", " ", h).strip() for h in re.findall(r"^- \*\*(.+?)\*\*", body, re.S | re.M)]
        out.append({"v": m.group(1), "date": m.group(2), "heads": heads[:6],
                    "text": re.sub(r"\s+", " ", body)[:MAX_TEXT]})
        if len(out) >= MAX_ENTRIES:
            break
    return out


def _fetch():
    global _fetching
    try:
        r = subprocess.run(["gh", "api", "-H", "Accept: application/vnd.github.raw",
                            f"repos/{REPO}/contents/VERSION_LOG.md?ref=main"],
                           capture_output=True, text=True, timeout=30)
        if r.returncode != 0:
            raise RuntimeError((r.stderr or r.stdout).strip()[:200])
        log = _parse(r.stdout)
        with _lock:
            _state.update({"main": log[0]["v"] if log else None, "log": log,
                           "main_checked": time.time(), "main_err": None})
    except Exception as e:  # noqa: BLE001
        with _lock:
            _state.update({"main_checked": time.time(), "main_err": str(e)[:200]})
    finally:
        _save()
        _fetching = False


def _save():
    with _lock:
        text = json.dumps(_state, ensure_ascii=False)
    tmp = CACHE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, CACHE)


def note_server(api_version):
    """poll.py 每轮调用：记下线上版本，必要时在后台刷新 main。"""
    global _fetching
    if api_version:
        with _lock:
            if _state.get("server") != api_version:
                _state["server_since"] = time.time()
            _state["server"] = api_version
            _state["server_checked"] = time.time()
    if not _fetching and time.time() - (_state.get("main_checked") or 0) > REFRESH_S:
        _fetching = True
        threading.Thread(target=_fetch, daemon=True).start()


def get():
    """给看板：线上版本、main 版本、落后几版，以及 change log（标出哪些版本线上还没有）。"""
    with _lock:
        s = dict(_state)
    sv, mv = _vnum(s.get("server")), _vnum(s.get("main"))
    log = []
    for e in s.get("log") or []:
        n = _vnum(e["v"])
        log.append(dict(e, pending=bool(sv is not None and n is not None and n > sv)))
    return {"server": s.get("server"), "main": s.get("main"),
            "behind": (mv - sv) if (sv is not None and mv is not None) else None,
            "server_checked": s.get("server_checked"), "main_checked": s.get("main_checked"),
            "main_err": s.get("main_err"), "log": log}
