"""Shared world memory: where we've seen NPCs/creatures/objects. Persisted to JSON."""
import json
import os
import threading
import time

PATH = os.path.join(os.path.dirname(__file__), "world_memory.json")
_lock = threading.Lock()
_mem = {"npcs": {}, "mobs": {}, "objects": {}}
if os.path.exists(PATH):
    try:
        _mem.update(json.load(open(PATH)))
    except ValueError:
        pass
_last_save = 0


def _save():
    global _last_save
    if time.time() - _last_save < 10:
        return
    _last_save = time.time()
    tmp = PATH + ".tmp"
    json.dump(_mem, open(tmp, "w"), ensure_ascii=False)
    os.replace(tmp, PATH)


def record(map_id, entities):
    """Remember positions of everything in a look() result."""
    with _lock:
        for e in entities:
            kind = e.get("kind")
            if kind == "player" or "pos" not in e:
                continue
            bucket = "npcs" if kind == "npc" else "objects" if kind == "object" else "mobs"
            key = f"{map_id}:{e['name']}"
            entry = _mem[bucket].setdefault(key, {"pos": [], "roles": e.get("roles", []),
                                                  "level": e.get("level")})
            p = [round(v, 1) for v in e["pos"]]
            if e.get("reaction"):
                entry["reaction"] = e["reaction"]     # P59：记下敌友，刷怪选点排除友方
            if bucket == "npcs":
                entry["pos"] = [p]
            elif all(abs(p[0] - q[0]) + abs(p[1] - q[1]) > 15 for q in entry["pos"]):
                entry["pos"] = (entry["pos"] + [p])[-30:]
        _save()


def find(map_id, name, bucket=None):
    """Known positions for an entity name (exact, then substring)."""
    with _lock:
        buckets = [bucket] if bucket else ["npcs", "mobs", "objects"]
        for exact in (True, False):
            for b in buckets:
                for key, v in _mem[b].items():
                    m, n = key.split(":", 1)
                    if int(m) != map_id:
                        continue
                    if (n == name) if exact else (name.lower() in n.lower()):
                        return v["pos"], n
    return [], None


def npcs_with_role(map_id, role):
    with _lock:
        return [(k.split(":", 1)[1], v["pos"][0]) for k, v in _mem["npcs"].items()
                if k.startswith(f"{map_id}:") and role in v.get("roles", []) and v["pos"]]


def mobs_in_level(map_id, lo, hi):
    with _lock:
        return [(k.split(":", 1)[1], v["pos"]) for k, v in _mem["mobs"].items()
                if k.startswith(f"{map_id}:") and v.get("level") and lo <= v["level"] <= hi]


def reaction(map_id, name):
    """P59：记下的敌友（hostile / neutral / friendly），没有记录时返回 None。"""
    with _lock:
        return (_mem["mobs"].get(f"{map_id}:{name}") or {}).get("reaction")
