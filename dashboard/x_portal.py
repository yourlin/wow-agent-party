"""Workshop portal (wow.agentnumber47.com/leaderboard) vs the GitHub main of its repo, for the page footer.

Which build is live: the portal does not report its version, so the files it serves (app.js, i18n.js,
style.css) are hashed like git does (blob sha1) and looked up in the history of those files on main.
The newest commit whose file matches is the deployed one; what main merged after it is waiting to deploy.

Change log: changelog/changelog.json on main (the workshop changelog, benilla#46). Each entry carries the
api_version of the game-server build that brings it; the game server's live api_version (bot/server_version.json,
written by the bot from server_info) says whether it is live. The portal's own Updates tab
(GET /leaderboard/api/changelog) only exists once the portal is deployed past it.

Read-only: public HTTPS GETs to the portal and `gh api` reads of the public repo, in a background thread at
most every 10 minutes; the page reads the result kept in memory (fetched again after a poller restart).
"""
import base64
import hashlib
import json
import os
import subprocess
import threading
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SERVER_VER = os.path.join(os.path.dirname(HERE), "bot", "server_version.json")
PORTAL = "https://wow.agentnumber47.com/leaderboard/"
REPO = "DamonDeng/wowwebapps"
FILES = ("app.js", "i18n.js", "style.css")
FRONT = "attendee_app/frontend/"
REFRESH_S = 600
MAX_COMMITS = 40          # history depth searched per file
MAX_PENDING = 30          # merged changes listed
MAX_LOG = 30              # changelog entries sent to the page

_lock = threading.Lock()
_busy = {"on": False}
_state = {}


def _gh(path):
    r = subprocess.run(["gh", "api", "-H", "Accept: application/vnd.github+json", path],
                       capture_output=True, text=True, timeout=30)
    if r.returncode:
        raise RuntimeError((r.stderr or r.stdout).strip()[:160] or f"gh api {path} failed")
    return json.loads(r.stdout)


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "wow-agent-party-dashboard"})
    with urllib.request.urlopen(req, timeout=20) as r:     # noqa: S310 (fixed https URL)
        return r.status, r.read()


def _blob_sha(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def _live_commit(blob_cache):
    """(commit sha, commit date, {file: matched?}) of the newest main commit whose frontend files equal the live ones."""
    found, match = None, {}
    for f in FILES:
        st, body = _get(PORTAL + f)
        want = _blob_sha(body)
        hits = None
        for c in _gh(f"repos/{REPO}/commits?sha=main&path={FRONT}{f}&per_page={MAX_COMMITS}"):
            key = f"{c['sha']}:{f}"
            if key not in blob_cache:
                blob_cache[key] = _gh(f"repos/{REPO}/contents/{FRONT}{f}?ref={c['sha']}")["sha"]
            if blob_cache[key] == want:
                hits = c
                break
        match[f] = bool(hits)
        if hits and (found is None or hits["commit"]["committer"]["date"] > found["commit"]["committer"]["date"]):
            found = hits
    return found, match


def _pending(base):
    """What main gained after `base`, newest first: one item per step of main's first-parent chain
    (a merged pull request, or a commit pushed straight to main)."""
    cmp = _gh(f"repos/{REPO}/compare/{base}...main?per_page=100")
    commits = cmp.get("commits") or []
    by = {c["sha"]: c for c in commits}
    out, tip = [], commits[-1]["sha"] if commits else None
    while tip in by and len(out) < MAX_PENDING:
        c = by[tip]
        first, _, rest = c["commit"]["message"].partition("\n")
        ps = c.get("parents") or []
        if len(ps) > 1 and all(p["sha"] not in by for p in ps[1:]):
            # a merge whose merged side is already live adds nothing: the live files match the pull
            # request's own commit (GitHub's path history skips the merge), so its merge is not pending
            tip = ps[0]["sha"]
            continue
        if first.startswith("Merge pull request #"):
            num = first.split("#", 1)[1].split()[0]
            title = rest.strip().splitlines()[0] if rest.strip() else first
            out.append({"pr": int(num) if num.isdigit() else None, "t": title[:140],
                        "at": c["commit"]["committer"]["date"], "sha": tip[:7]})
        else:
            out.append({"pr": None, "t": first[:140], "at": c["commit"]["committer"]["date"], "sha": tip[:7]})
        ps = c.get("parents") or []
        tip = ps[0]["sha"] if ps else None
    return len(out), out


def _vnum(v):
    s = str(v or "").rsplit(".", 1)[-1]
    return int(s) if s.isdigit() else None


def _changelog():
    raw = _gh(f"repos/{REPO}/contents/changelog/changelog.json?ref=main")
    doc = json.loads(base64.b64decode(raw["content"]).decode("utf-8"))
    return [e for e in doc.get("entries") or [] if isinstance(e, dict) and isinstance(e.get("id"), int)]


def _fetch():
    try:
        with _lock:
            blobs = dict(_state.get("blobs") or {})
        out = {"checked": time.time()}
        live, match = _live_commit(blobs)
        out["match"] = match
        if live:
            out["live"] = {"sha": live["sha"][:7], "at": live["commit"]["committer"]["date"],
                           "t": live["commit"]["message"].split("\n")[0][:140]}
            out["behind"], out["pending"] = _pending(live["sha"])
        try:
            st, _ = _get(PORTAL + "api/changelog?limit=1")
            out["updates_tab"] = st == 200
        except Exception:  # noqa: BLE001  (404 = not deployed yet)
            out["updates_tab"] = False
        log = _changelog()
        out["log"] = [{k: e.get(k) for k in ("id", "published_at", "api_version", "category", "breaking",
                                             "title", "title_zh", "agent_guidance")} for e in log][-MAX_LOG:]
        out["log_total"] = len(log)
        out.pop("err", None)
        with _lock:
            _state.update(out)
            _state["blobs"] = dict(list(blobs.items())[-400:])
    except Exception as e:  # noqa: BLE001
        with _lock:
            _state["err"] = f"{type(e).__name__}: {str(e)[:160]}"
            _state["checked"] = time.time()
    finally:
        _busy["on"] = False


def collect(data):
    now = time.time()
    with _lock:
        stale = now - (_state.get("checked") or 0) >= REFRESH_S
        if stale and not _busy["on"]:
            _busy["on"] = True
            threading.Thread(target=_fetch, daemon=True).start()
        s = {k: v for k, v in _state.items() if k != "blobs"}
    try:
        sv = json.load(open(SERVER_VER, encoding="utf-8"))
    except (OSError, ValueError):
        sv = {}
    srv = _vnum(sv.get("api_version"))
    s["server"] = sv.get("api_version")
    for e in s.get("log") or []:
        need = _vnum(e.get("api_version"))
        e["live"] = None if need is None or srv is None else srv >= need
    s["log_pending"] = sum(1 for e in s.get("log") or [] if e.get("live") is False)
    return s
