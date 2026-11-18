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
            out.append([node.targets[0].id, val if isinstance(val, (int, float, str, bool)) else json.dumps(val, ensure_ascii=False)[:60], com[:120]])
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
    parts = re.split(r"^## 主 agent 处理结果.*$", txt, flags=re.M)
    props = re.findall(r"^### (P\d+)(.*)$", parts[0], flags=re.M)
    done = []
    for p in parts[1:]:
        done += re.findall(r"^- (P\d+) *(.*)$", p, flags=re.M)
    dmap = {k: v for k, v in done}
    items = [[k, t.strip(), dmap.get(k)] for k, t in props]
    return {"n": len(props), "done": len(dmap), "items": items[-10:]}


def node(agent):
    j = journal(agent)
    rep = _json(os.path.join(AG, agent, "report.json"), [])
    if not isinstance(rep, list):
        rep = []
    return {"last": _mt(os.path.join(AG, agent, "journal.md")), "journal": j, "decision": decision(j),
            "reports": rep[-8:], "rep_n": len(rep), "rep_high": sum(1 for r in rep if r.get("severity") == "high"),
            "ver": versions(agent)}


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
    return out
