"""Workshop leaderboard (https://wow.agentnumber47.com/leaderboard/) for the dashboard.

Signs in with the spectator account from <repo>/.env (WOW_USER / WOW_PASS), keeps the session cookie in
memory, re-signs in when the session ends, and fetches api/leaderboard at most every LB_EVERY seconds.
Returns a trimmed copy with only what the page shows; credentials, cookies and internal ids never leave
this module. Read-only: the only POST is the login itself.
"""
import http.cookiejar
import json
import os
import sys
import time
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = "https://wow.agentnumber47.com/leaderboard/"
LB_EVERY = 60          # seconds between fetches
RETRY_AFTER = 120      # back-off after a failure
TIMEOUT = 15
HDR = {"X-Requested-With": "wowwebapps", "User-Agent": "wow-agent-party-dashboard"}

CLS = {1: "warrior", 2: "paladin", 3: "hunter", 4: "rogue", 5: "priest", 7: "shaman", 8: "mage", 9: "warlock",
       11: "druid"}
RACE = {1: "人类", 2: "兽人", 3: "矮人", 4: "暗夜精灵", 5: "亡灵", 6: "牛头人", 7: "侏儒", 8: "巨魔"}


def _creds():
    env = {}
    try:
        with open(os.path.join(os.path.dirname(HERE), ".env"), encoding="utf-8") as f:
            for ln in f:
                ln = ln.strip()
                if ln and not ln.startswith("#") and "=" in ln:
                    k, v = ln.split("=", 1)
                    env[k.strip()] = v.strip()
    except OSError:
        pass
    env.update({k: v for k, v in os.environ.items() if k in ("WOW_USER", "WOW_PASS")})
    return env.get("WOW_USER", ""), env.get("WOW_PASS", "")


_jar = http.cookiejar.CookieJar()
_op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(_jar))
_state = {"t": 0.0, "next": 0.0, "data": None, "err": None, "logged_in": False}


def _login():
    user, pw = _creds()
    if not user or not pw:
        raise RuntimeError("WOW_USER / WOW_PASS missing in .env")
    req = urllib.request.Request(BASE + "api/login", data=json.dumps({"username": user, "password": pw}).encode(),
                                 headers={**HDR, "Content-Type": "application/json"}, method="POST")
    try:
        with _op.open(req, timeout=TIMEOUT) as r:
            r.read()
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"login failed: HTTP {e.code}") from None
    _state["logged_in"] = True


def _get(path):
    with _op.open(urllib.request.Request(BASE + path, headers=HDR), timeout=TIMEOUT) as r:
        return json.load(r)


def _fetch():
    if not _state["logged_in"]:
        _login()
    try:
        return _get("api/leaderboard")
    except urllib.error.HTTPError as e:
        if e.code != 401:
            raise
        _state["logged_in"] = False      # session ended: sign in again once
        _login()
        return _get("api/leaderboard")


def _char(c):
    c = c or {}
    return {"name": c.get("name"), "cls": CLS.get(c.get("class"), "?"), "race": RACE.get(c.get("race"), ""),
            "lv": c.get("level"), "ilvl": c.get("avg_ilvl"), "eq": c.get("equipped"), "gold": c.get("gold"),
            "played": c.get("played_h"), "score": c.get("score"), "bd": c.get("breakdown") or None,
            # 分项的输入（门户分数明细里的小字）：任务经验占比之和、首次击杀的首领数、首次通关的副本数、成就点
            "qs": c.get("quest_share"), "bosses": c.get("dungeon_bosses"), "clears": c.get("dungeon_clears"),
            "ach": c.get("ach_points")}


def _trim(d):
    rows = []
    for a in d.get("attendees") or []:
        rows.append({"rank": a.get("rank"), "who": a.get("attendee"), "you": bool(a.get("you")),
                     "score": a.get("total_score"), "n_acc": a.get("account_count"), "bd": a.get("breakdown") or None,
                     "accounts": [{"user": x.get("username"), "chars": x.get("char_count"),
                                   "top": _char(x.get("top_char"))} for x in a.get("accounts") or []]})
    rows.sort(key=lambda r: (r["rank"] if r["rank"] is not None else 1e9))
    return {"rows": rows, "weights": d.get("weights") or {}, "count": d.get("count", len(rows))}


def get():
    """Latest leaderboard for the page: {"rows", "weights", "count", "t" (epoch of the data), "err"}."""
    now = time.time()
    if now >= _state["next"]:
        try:
            _state["data"] = _trim(_fetch())
            _state["t"], _state["err"], _state["next"] = now, None, now + LB_EVERY
        except Exception as e:  # noqa: BLE001
            _state["err"], _state["next"] = str(e)[:160], now + RETRY_AFTER
            print(f"leaderboard: {_state['err']}", file=sys.stderr, flush=True)
    if _state["data"] is None:
        return {"rows": [], "weights": {}, "count": 0, "t": None, "err": _state["err"]}
    return {**_state["data"], "t": _state["t"], "err": _state["err"]}


_extra = {}          # path -> {"t", "next", "data", "err"}


def get_api(path, every=300):
    """Another portal API with the same spectator session (e.g. "api/dungeons", "api/warroom"), fetched at most
    every `every` seconds. Returns (data or None, error or None). Used by the dungeon tab (x_dungeon.py):
    the portal has the server's boss-kill history and the dungeon floor plans' boss positions."""
    now = time.time()
    s = _extra.setdefault(path, {"t": 0.0, "next": 0.0, "data": None, "err": None})
    if now >= s["next"]:
        try:
            if not _state["logged_in"]:
                _login()
            try:
                s["data"] = _get(path)
            except urllib.error.HTTPError as e:
                if e.code != 401:
                    raise
                _state["logged_in"] = False
                _login()
                s["data"] = _get(path)
            s["t"], s["err"], s["next"] = now, None, now + every
        except Exception as e:  # noqa: BLE001
            s["err"], s["next"] = str(e)[:160], now + RETRY_AFTER
            print(f"portal {path}: {s['err']}", file=sys.stderr, flush=True)
    return s["data"], s["err"]


def get_public(path, every=86400):
    """A public portal file (e.g. "maps/dungeons/index.json"), no session, cached like get_api."""
    now = time.time()
    s = _extra.setdefault("pub:" + path, {"t": 0.0, "next": 0.0, "data": None, "err": None})
    if now >= s["next"]:
        try:
            with urllib.request.urlopen(urllib.request.Request(BASE + path, headers=HDR), timeout=TIMEOUT) as r:
                s["data"] = json.load(r)
            s["t"], s["err"], s["next"] = now, None, now + every
        except Exception as e:  # noqa: BLE001
            s["err"], s["next"] = str(e)[:160], now + RETRY_AFTER
            print(f"portal {path}: {s['err']}", file=sys.stderr, flush=True)
    return s["data"], s["err"]


if __name__ == "__main__":
    lb = get()
    print(json.dumps({"count": lb["count"], "err": lb["err"], "top3": lb["rows"][:3]}, ensure_ascii=False, indent=1))
