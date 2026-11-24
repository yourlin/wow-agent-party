"""经验 OKR tab（用户 2026-11-24「把经验增长作为 OKR」「团队经验获取效率优先」）。只读：

  bot/okr.json        bot/xpokr.py 每 5 分钟写：目标、KR、当前打法和原因、各打法的估计 / 实测效率
  bot/okr_state.json  各段（一种打法跑的一段时间）的记录
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load(p, d):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return d


def collect(data):
    okr = _load(os.path.join(ROOT, "bot", "okr.json"), None)
    if not okr:
        return {"error": "bot/okr.json 还没生成（metrics/kpi.py 每 5 分钟写一次）"}
    st = _load(os.path.join(ROOT, "bot", "okr_state.json"), {})
    okr["segments"] = (st.get("segments") or [])[-12:]
    return okr
