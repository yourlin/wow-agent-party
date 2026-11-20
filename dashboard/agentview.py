"""Local data for the Agent 工作状态 tab (3-layer supervising LLM agents). Read-only, no API calls.

Sources (all under the repo root, never written):
  agents/<id>/journal.md (mtime = last run), report.json, kpi.json, advice.json, directives.json,
  proposals.md, versions/ (one backup per code change)
  agents/should_run.py (run as a subprocess at most every SHOULD_EVERY seconds -> "下一轮将运行")
  bot/roles/<Name>.py, bot/roles/party_<X>.py (module-level constant assignments, parsed with ast)
  bot/run.log tail (定位分配 / 战斗分工 lines)
"""
import ast
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AG = os.path.join(ROOT, "agents")
ROLES = os.path.join(ROOT, "bot", "roles")
LOG = os.path.join(ROOT, "bot", "run.log")
CHARS = ["Linyeshone", "Linyeshthree", "Linyeshfour", "Linyeshtwo", "Linyeshfive"]
PARTY = {"A": ["Linyeshone", "Linyeshthree", "Linyeshfour"], "B": ["Linyeshtwo", "Linyeshfive"]}
PARTY_OF_N = {1: "A", 3: "A", 4: "A", 2: "B", 5: "B"}
SHOULD_EVERY = 180
LOG_TAIL = 1_500_000
_should = {"t": 0, "v": None}


def _json(p, default):
    try:
        return json.load(open(p, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return default


def _mt(p):
    try:
        return os.path.getmtime(p)
    except OSError:
        return None


def journal(agent):
    """Last '## ' entry of journal.md -> {title, lines}."""
    try:
        txt = open(os.path.join(AG, agent, "journal.md"), encoding="utf-8").read()
    except OSError:
        return None
    blocks = re.split(r"^## ", txt, flags=re.M)
    if len(blocks) < 2:
        return {"title": "", "lines": [ln.strip() for ln in txt.splitlines() if ln.strip()][-6:]}
    b = blocks[-1].splitlines()
    lines = [ln.strip()[2:] if ln.strip().startswith("- ") else ln.strip() for ln in b[1:] if ln.strip()]
    return {"title": b[0].strip(), "lines": lines[:12], "n": len(blocks) - 1}


def decision(j):
    if not j:
        return None
    for key in ("决定", "改动", "判断"):
        for ln in j["lines"]:
            if ln.startswith(key):
                return ln
    return j["lines"][-1] if j["lines"] else None


def versions(agent):
    d = os.path.join(AG, agent, "versions")
    try:
        fs = [f for f in os.listdir(d) if not f.startswith(".")]
    except OSError:
        return {"n": 0, "last": None, "files": []}
    ts = [(os.path.getmtime(os.path.join(d, f)), f) for f in fs]
    ts.sort()
    return {"n": len(fs), "last": ts[-1][0] if ts else None, "files": [f for _, f in ts][-6:]}


def role_params(path):
    """Module-level simple assignments (NAME = constant / list / tuple / dict) with trailing comments."""
    try:
        src = open(path, encoding="utf-8").read()
        tree = ast.parse(src)
    except Exception:  # noqa: BLE001
        return []
    lines = src.splitlines()
    out = []
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            try:
                val = ast.literal_eval(node.value)
            except Exception:  # noqa: BLE001
                continue
            ln = lines[node.lineno - 1]
            com = ln.split("#", 1)[1].strip() if "#" in ln else ""
            out.append([node.targets[0].id, val if isinstance(val, (int, float, str, bool)) else
                        json.dumps(val, ensure_ascii=False, default=lambda o: sorted(o, key=str) if isinstance(o, (set, frozenset)) else str(o))[:60],
                        com[:120]])                # 手册里的集合（如 {"Murloc"}）按列表显示，不让整页读取失败
    return out


def should_run():
    now = time.time()
    if _should["v"] is None or now - _should["t"] >= SHOULD_EVERY:
        _should["t"] = now
        try:
            r = subprocess.run([sys.executable, "-I", os.path.join(AG, "should_run.py")], capture_output=True,
                               text=True, timeout=20, cwd=ROOT)
            v = json.loads(r.stdout)
            _should["v"] = {"run": v.get("run") or [], "why": v.get("why") or {}, "t": now}
        except Exception as e:  # noqa: BLE001
            _should["v"] = {"run": [], "why": {}, "t": now, "error": str(e)[:120]}
    return _should["v"]


ASSIGN_RE = re.compile(r"\[(\d\d:\d\d:\d\d)\]\[a(\d)\] 小队([AB])定位分配：(.*)")
DUTY_RE = re.compile(r"\[(\d\d:\d\d:\d\d)\]\[a(\d)\] 战斗分工：(.*)")


def log_party():
    out = {"A": {"assign": None, "duty": []}, "B": {"assign": None, "duty": []}}
    try:
        st = os.stat(LOG)
        with open(LOG, encoding="utf-8", errors="replace") as f:
            f.seek(max(0, st.st_size - LOG_TAIL))
            lines = f.read().splitlines()
    except OSError:
        return out
    for ln in lines:
        m = ASSIGN_RE.match(ln)
        if m:
            roles = {}
            for part in re.split(r"[，,]\s*", m.group(4)):
                if "=" in part:
                    k, v = part.split("=", 1)
                    roles[k.strip()] = v.strip()
            out[m.group(3)]["assign"] = {"t": m.group(1), "roles": roles}
            continue
        m = DUTY_RE.match(ln)
        if m:
            p = PARTY_OF_N.get(int(m.group(2)))
            if p:
                out[p]["duty"].append([m.group(1), m.group(3)[:200]])
                out[p]["duty"] = out[p]["duty"][-4:]
    return out


def proposals():
    try:
        txt = open(os.path.join(AG, "supervisor", "proposals.md"), encoding="utf-8").read()
    except OSError:
        return None
    # 每轮的方案是「### Pxx（高）标题」，主 agent 的结果是「- Pxx 已实现：…」（同一编号以最后一次为准）
    titles = {}
    for k, t in re.findall(r"^### (P\d+)(.*)$", txt, flags=re.M):
        titles.pop(k, None)
        titles[k] = t
    dmap = {}
    for k, v in re.findall(r"^- (P\d+) *(.*)$", txt, flags=re.M):
        dmap[k] = v
    items = [[k, t.strip(), dmap.get(k)] for k, t in titles.items()]
    return {"n": len(items), "done": sum(1 for x in items if x[2]), "items": items[-10:]}


def node(agent):
    j = journal(agent)
    rep = _json(os.path.join(AG, agent, "report.json"), [])
    if not isinstance(rep, list):
        rep = []
    gl = (_json(os.path.join(AG, agent, "guidelines.json"), {}) or {}).get("items") or []
    return {"last": _mt(os.path.join(AG, agent, "journal.md")), "journal": j, "decision": decision(j),
            "reports": rep[-8:], "rep_n": len(rep), "rep_high": sum(1 for r in rep if r.get("severity") == "high"),
            "ver": versions(agent),
            "gl": {"s": sum(1 for g in gl if g.get("scope") == "strategic"),
                   "t": sum(1 for g in gl if g.get("scope") == "tactical"),
                   "items": [[g.get("id"), g.get("scope"), g.get("domain"), g.get("text")] for g in gl][-12:]}}


def collect():
    out = {"should": should_run(), "nodes": {}, "log": log_party()}
    for c in CHARS:
        n = node(c)
        n["params"] = role_params(os.path.join(ROLES, f"{c}.py"))
        n["kpi"] = (_json(os.path.join(AG, c, "kpi.json"), {}) or {}).get("last_60m")
        out["nodes"][c] = n
    for p in "AB":
        ag = f"party_{p}"
        n = node(ag)
        k = _json(os.path.join(AG, ag, "kpi.json"), {}) or {}
        n["kpi"] = {kk: v for kk, v in k.items() if kk != "members"}
        n["advice"] = _json(os.path.join(AG, ag, "advice.json"), {})
        n["params"] = role_params(os.path.join(ROLES, f"party_{p}.py"))
        out["nodes"][ag] = n
    s = node("supervisor")
    s["directives"] = _json(os.path.join(AG, "supervisor", "directives.json"), {})
    s["proposals"] = proposals()
    s["kpi_t"] = _mt(os.path.join(AG, "supervisor", "kpi.json"))
    out["nodes"]["supervisor"] = s
    out["rounds"] = rounds()
    return out


CRON_MIN = (13, 43)        # 定时任务 28880991 每小时第 13、43 分启动一轮（agents/SCHEDULE.md）


def rounds(n=12):
    """agents/rounds.jsonl 最后 n 轮（主 agent 每轮末尾追加一行）+ 下一轮的启动时间。"""
    out = []
    try:
        with open(os.path.join(AG, "rounds.jsonl"), encoding="utf-8") as f:
            for ln in f.readlines()[-n:]:
                try:
                    out.append(json.loads(ln))
                except ValueError:
                    pass
    except OSError:
        pass
    now = time.time()
    t = int(now // 60) * 60
    nxt = next(t + k * 60 for k in range(1, 62) if time.localtime(t + k * 60).tm_min in CRON_MIN)
    return {"items": out[::-1], "next": nxt, "every": "每小时 :13 / :43"}
