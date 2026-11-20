"""导出每个区域「解开地图迷雾」要去的探索点：bot/explore_points.json。

数据：客户端 DBC（1.12）
  WorldMapArea.dbc   每个区域地图：id, map, area id, 名字, 世界坐标范围（left/right/top/bottom）
  WorldMapOverlay.dbc 地图上每块迷雾：所属区域地图、对应的子区域 AreaTable id、贴图在 1002x668 地图上的位置和大小
  AreaTable.dbc       子区域：名字、探索等级（ExplorationLevel）
迷雾贴图的中心换算回世界坐标就是这个子区域的探索点（走进子区域，服务器就把它标为已探索）。
输出：{区域名: {"map", "area", "points": [{"name", "area", "level", "x", "y"}]}}
用法：python3 scripts/export_explore_points.py
"""
import json
import os
import struct

DBC = "/home/ec2-user/cmangos-build/data/dbc"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bot", "explore_points.json")


def read(name):
    b = open(os.path.join(DBC, name), "rb").read()
    _, n, f, rs, ss = struct.unpack("<4s4i", b[:20])
    recs = [b[20 + i * rs:20 + (i + 1) * rs] for i in range(n)]
    strs = b[20 + n * rs:]

    def s(off):
        return strs[off:strs.index(b"\0", off)].decode("utf-8", "replace")
    return recs, f, s


def u32(r, i):
    return struct.unpack_from("<I", r, i * 4)[0]


def f32(r, i):
    return struct.unpack_from("<f", r, i * 4)[0]


# AreaTable 1.12: 0 id, 1 map, 2 parent area, 3 explore bit, 4 flags, ..., 10 exploration level, 11 name(enUS)
recs, nf, s = read("AreaTable.dbc")
area = {}
for r in recs:
    area[u32(r, 0)] = {"map": u32(r, 1), "parent": u32(r, 2), "level": u32(r, 10), "name": s(u32(r, 11))}

# WorldMapArea 1.12: 0 id, 1 map, 2 area, 3 name, 4 left, 5 right, 6 top, 7 bottom
recs, nf, s = read("WorldMapArea.dbc")
wma = {}
for r in recs:
    wma[u32(r, 0)] = {"map": u32(r, 1), "area": u32(r, 2), "name": s(u32(r, 3)),
                      "L": f32(r, 4), "R": f32(r, 5), "T": f32(r, 6), "B": f32(r, 7)}

# WorldMapOverlay 1.12: 0 id, 1 map area id, 2-5 area ids, 6 mapPointX, 7 mapPointY, 8 texture name,
#                       9 width, 10 height, 11 offsetX, 12 offsetY, 13-16 hit rect
recs, nf, s = read("WorldMapOverlay.dbc")
out = {}
for r in recs:
    w = wma.get(u32(r, 1))
    if not w or not w["area"]:
        continue
    aid = next((u32(r, i) for i in range(2, 6) if u32(r, i)), 0)
    a = area.get(aid)
    if not a:
        continue
    px = u32(r, 11) + u32(r, 9) / 2
    py = u32(r, 12) + u32(r, 10) / 2
    # 地图贴图 1002x668：左上角是 (L, T)，x 向右对应世界 y 变小，y 向下对应世界 x 变小
    wy = w["L"] - px / 1002 * (w["L"] - w["R"])
    wx = w["T"] - py / 668 * (w["T"] - w["B"])
    z = out.setdefault(w["name"], {"map": w["map"], "area": w["area"], "level": area.get(w["area"], {}).get("level"),
                                    "zone_name": area.get(w["area"], {}).get("name"), "points": []})
    z["points"].append({"name": a["name"], "area": aid, "level": a["level"], "x": round(wx, 1), "y": round(wy, 1)})
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=0)
print(f"{len(out)} 个区域，{sum(len(v['points']) for v in out.values())} 个探索点 → {OUT}")
for k in ("Elwynn", "Westfall", "DunMorogh", "LochModan"):
    z = out.get(k)
    if z:
        print(k, z["map"], z["level"], [(p["name"], p["level"], p["x"], p["y"]) for p in z["points"][:6]])
