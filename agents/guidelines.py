"""每个 agent 的「演化指导」存储（参考 SCOPE: Prompt Evolution for Enhancing Agent Effectiveness, arXiv 2512.15374）。

论文的做法搬到这里：
  - 指导从执行记录（run.log、kpi、交任务失败）里合成，分两种：corrective（有明确报错 / 失败信号）和
    enhancement（没报错但做得不够好，用「效率」「稳健」两个视角各看一遍）。
  - 双流记忆：tactical（只对眼下这段有效，TACTICAL_TTL 后过期）和 strategic（长期有效）。
    新指导先进 tactical；只有 confidence ≥ PROMOTE_CONF 并且被 supervisor 复查确认有效（verify --ok）的才升到 strategic，
    复查无效的直接删掉。
  - strategic 每个 domain 最多 CAP_PER_DOMAIN 条；超了要 supervisor 做合并（冲突合并 / 被更一般的规则覆盖的删掉 /
    相似的合成一条），本工具只做去重和提示。
  - 渲染成 agents/<id>/guidelines.md，放在每个 agent 任务提示的最前面（论文：放 system prompt 效果最好）。

文件：agents/<id>/guidelines.json  {"items": [ {id, text, kind, scope, domain, conf, evidence, round, t, verified, hits} ]}

用法（supervisor 和主 agent 调用；只改 agents/<id>/guidelines.{json,md}）：
  python3 agents/guidelines.py add <agent> --text "..." --kind corrective|enhancement --domain 战斗 \
          --conf 0.9 --evidence "run.log 22:31 …" [--strategic] [--round 19]
  python3 agents/guidelines.py verify <agent> <gid> --ok|--bad [--note "..."]
  python3 agents/guidelines.py drop <agent> <gid> [--note "..."]
  python3 agents/guidelines.py replace <agent> <gid1,gid2,...> --text "合并后的一条" --domain 战斗 --conf 0.9
  python3 agents/guidelines.py tick              # 过期 tactical、去重、超额提示、重新渲染全部 guidelines.md
  python3 agents/guidelines.py show [<agent>]    # 打印当前指导（含 id），给 supervisor 看
  python3 agents/guidelines.py archive-rounds supervisor --keep 3   # memory.md 里「## 第 N 轮数据」只留最近 3 轮
"""
import argparse
import difflib
import json
import os
import re
import sys
import time

# P656（用户 2026-11-28 18:20 批准）：时间戳一律按北京时间写和比。supervisor 会话跑在 UTC，tick 按北京时间跑，
# 用本机时区时新写的 tactical 指导会被提前判过期（修前 5 次）
os.environ["TZ"] = "Asia/Shanghai"
time.tzset()

A = os.path.dirname(os.path.abspath(__file__))
AGENTS = ["Linyeshone", "Linyeshtwo", "Linyeshthree", "Linyeshfour", "Linyeshfive", "party_A", "party_B", "supervisor"]
DOMAINS = ["战斗", "治疗", "移动寻路", "任务", "背包装备", "专业", "配合", "资源节奏", "诊断判断"]
TACTICAL_TTL = 2 * 3600        # tactical 指导 2 小时后过期（大约 4 轮）
PROMOTE_CONF = 0.85            # 论文的分类阈值
CAP_PER_DOMAIN = 10            # 论文：strategic 每个 domain 上限 10 条
DUP_RATIO = 0.85               # 文本相似度 ≥ 这个值算重复


def _path(agent, ext="json"):
    return os.path.join(A, agent, f"guidelines.{ext}")


def load(agent):
    try:
        d = json.load(open(_path(agent), encoding="utf-8"))
        return d if isinstance(d, dict) and isinstance(d.get("items"), list) else {"items": []}
    except (OSError, ValueError):
        return {"items": []}


def save(agent, d):
    os.makedirs(os.path.join(A, agent), exist_ok=True)
    p = _path(agent)
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(p + ".tmp", p)
    render(agent, d)


def _norm(s):
    return re.sub(r"[\s，。,.；;：:！!（）()「」\"'`]+", "", s or "").lower()


def _dup(text, items):
    n = _norm(text)
    for it in items:
        if difflib.SequenceMatcher(None, n, _norm(it["text"])).ratio() >= DUP_RATIO:
            return it
    return None


def _new_id(d):
    nums = [int(it["id"][1:]) for it in d["items"] if re.fullmatch(r"g\d+", str(it.get("id")))]
    return f"g{max(nums, default=0) + 1}"


def add(agent, text, kind, domain, conf, evidence="", strategic=False, rnd=None):
    if agent not in AGENTS:
        sys.exit(f"未知 agent：{agent}")
    if domain not in DOMAINS:
        sys.exit(f"domain 只能是 {DOMAINS}")
    text = text.strip()
    if not text or len(text) > 200:
        sys.exit("指导要 1–3 行、200 字以内（论文：BRIEF, 1-3 lines）")
    d = load(agent)
    hit = _dup(text, d["items"])
    if hit:
        hit["hits"] = hit.get("hits", 0) + 1
        hit["conf"] = max(hit.get("conf", 0), conf)
        save(agent, d)
        print(f"重复：并入 {hit['id']}（{hit['text'][:40]}），hits={hit['hits']}")
        return hit["id"]
    # strategic 只接受高置信度；否则一律先进 tactical，等复查
    scope = "strategic" if strategic and conf >= PROMOTE_CONF else "tactical"
    it = {"id": _new_id(d), "text": text, "kind": kind, "scope": scope, "domain": domain, "conf": round(conf, 2),
          "evidence": evidence[:300], "round": rnd, "t": time.strftime("%Y-%m-%d %H:%M:%S"), "verified": None, "hits": 0}
    d["items"].append(it)
    save(agent, d)
    print(f"新增 {it['id']}（{scope}）")
    return it["id"]


def verify(agent, gid, ok, note=""):
    d = load(agent)
    it = next((x for x in d["items"] if x["id"] == gid), None)
    if not it:
        sys.exit(f"{agent} 没有 {gid}")
    if not ok:
        d["items"].remove(it)
        _log(agent, f"复查无效，删除 {gid}：{it['text']}（{note}）")
    else:
        it["verified"] = time.strftime("%Y-%m-%d %H:%M:%S")
        if it["scope"] == "tactical" and it.get("conf", 0) >= PROMOTE_CONF:
            it["scope"] = "strategic"
            _log(agent, f"复查有效，升为长期 {gid}：{it['text']}（{note}）")
        else:
            _log(agent, f"复查有效 {gid}（{note}）")
    save(agent, d)


def drop(agent, gid, note=""):
    d = load(agent)
    it = next((x for x in d["items"] if x["id"] == gid), None)
    if it:
        d["items"].remove(it)
        _log(agent, f"删除 {gid}：{it['text']}（{note}）")
        save(agent, d)


def replace(agent, gids, text, domain, conf):
    """合并：把几条换成一条（冲突合并、被覆盖删除、相似合成）。新条目继承最早的时间和已复查状态。"""
    d = load(agent)
    olds = [x for x in d["items"] if x["id"] in gids]
    if not olds:
        sys.exit("一条都没找到")
    for o in olds:
        d["items"].remove(o)
    it = {"id": _new_id(d), "text": text.strip(), "kind": olds[0].get("kind", "enhancement"),
          "scope": "strategic" if any(o["scope"] == "strategic" for o in olds) else "tactical",
          "domain": domain, "conf": round(conf, 2), "evidence": "合并自 " + ",".join(o["id"] for o in olds),
          "round": max((o.get("round") or 0) for o in olds) or None, "t": min(o["t"] for o in olds),
          "verified": max((o.get("verified") or "") for o in olds) or None, "hits": sum(o.get("hits", 0) for o in olds)}
    d["items"].append(it)
    _log(agent, f"合并 {','.join(gids)} → {it['id']}：{it['text']}")
    save(agent, d)
    print(f"合并为 {it['id']}")


def _log(agent, msg):
    with open(os.path.join(A, agent, "guidelines.log"), "a", encoding="utf-8") as f:
        f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n")


def render(agent, d=None):
    d = d or load(agent)
    strat = [x for x in d["items"] if x["scope"] == "strategic"]
    tact = [x for x in d["items"] if x["scope"] == "tactical"]
    L = [f"# {agent} 的演化指导（agents/guidelines.py 生成，不要手改）",
         "", "先读这里再做其他事。这些是从你过去的执行记录里总结出来的规则：长期规则一直有效；",
         "眼下规则只针对最近一段时间，2 小时后自动过期。和任务说明冲突时以任务说明为准，并在 journal 里写明。", ""]
    if strat:
        L.append("## 长期规则")
        for dm in DOMAINS:
            xs = [x for x in strat if x["domain"] == dm]
            if xs:
                L.append(f"### {dm}")
                L += [f"- [{x['id']}] {x['text']}" for x in xs]
        L.append("")
    if tact:
        L.append("## 眼下规则（待复查）")
        L += [f"- [{x['id']}·{x['domain']}] {x['text']}" for x in tact]
        L.append("")
    if not strat and not tact:
        L.append("（暂无）")
    with open(_path(agent, "md") + ".tmp", "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    os.replace(_path(agent, "md") + ".tmp", _path(agent, "md"))


def tick():
    now = time.time()
    over = []
    for ag in AGENTS:
        d = load(ag)
        keep = []
        for x in d["items"]:
            age = now - time.mktime(time.strptime(x["t"], "%Y-%m-%d %H:%M:%S"))
            if x["scope"] == "tactical" and age > TACTICAL_TTL and not x.get("verified"):
                _log(ag, f"过期 {x['id']}：{x['text']}")
                continue
            dup = _dup(x["text"], keep)
            if dup:
                dup["hits"] = dup.get("hits", 0) + 1 + x.get("hits", 0)
                if x["scope"] == "strategic":
                    dup["scope"] = "strategic"
                _log(ag, f"去重：{x['id']} 并入 {dup['id']}")
                continue
            keep.append(x)
        d["items"] = keep
        save(ag, d)
        for dm in DOMAINS:
            n = sum(1 for x in keep if x["scope"] == "strategic" and x["domain"] == dm)
            if n > CAP_PER_DOMAIN:
                over.append(f"{ag}/{dm}: {n} 条 > {CAP_PER_DOMAIN}")
    if over:
        print("需要合并（冲突合并 / 覆盖删除 / 相似合成）：" + "；".join(over))
    print("tick 完成")


def show(agent=None):
    for ag in ([agent] if agent else AGENTS):
        d = load(ag)
        if not d["items"]:
            continue
        print(f"== {ag}")
        for x in d["items"]:
            v = "✓" if x.get("verified") else " "
            print(f"  {x['id']:>4} {v} {x['scope'][:5]} {x['domain']} conf={x.get('conf')} hits={x.get('hits', 0)}  {x['text']}")


def archive_rounds(agent, keep):
    """memory.md 里每轮的数据小节（## 第 N 轮数据…）只留最近 keep 轮，其余移到 memory_archive.md。"""
    p = os.path.join(A, agent, "memory.md")
    txt = open(p, encoding="utf-8").read()
    parts = re.split(r"(?m)^(?=## )", txt)
    rounds = [i for i, s in enumerate(parts) if re.match(r"## 第 ?\d+ ?轮数据", s)]
    old = rounds[:-keep] if keep else rounds
    if not old:
        print("没有要归档的轮次")
        return
    with open(os.path.join(A, agent, "memory_archive.md"), "a", encoding="utf-8") as f:
        f.write("".join(parts[i] for i in old))
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        f.write("".join(s for i, s in enumerate(parts) if i not in set(old)))
    os.replace(p + ".tmp", p)
    print(f"归档 {len(old)} 轮到 memory_archive.md")


def main():
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("add")
    a.add_argument("agent")
    a.add_argument("--text", required=True)
    a.add_argument("--kind", choices=["corrective", "enhancement"], required=True)
    a.add_argument("--domain", required=True)
    a.add_argument("--conf", type=float, required=True)
    a.add_argument("--evidence", default="")
    a.add_argument("--strategic", action="store_true")
    a.add_argument("--round", type=int)
    v = sp.add_parser("verify")
    v.add_argument("agent")
    v.add_argument("gid")
    g = v.add_mutually_exclusive_group(required=True)
    g.add_argument("--ok", action="store_true")
    g.add_argument("--bad", action="store_true")
    v.add_argument("--note", default="")
    dr = sp.add_parser("drop")
    dr.add_argument("agent")
    dr.add_argument("gid")
    dr.add_argument("--note", default="")
    r = sp.add_parser("replace")
    r.add_argument("agent")
    r.add_argument("gids")
    r.add_argument("--text", required=True)
    r.add_argument("--domain", required=True)
    r.add_argument("--conf", type=float, required=True)
    sp.add_parser("tick")
    s = sp.add_parser("show")
    s.add_argument("agent", nargs="?")
    ar = sp.add_parser("archive-rounds")
    ar.add_argument("agent")
    ar.add_argument("--keep", type=int, default=3)
    x = ap.parse_args()
    if x.cmd == "add":
        add(x.agent, x.text, x.kind, x.domain, x.conf, x.evidence, x.strategic, x.round)
    elif x.cmd == "verify":
        verify(x.agent, x.gid, x.ok, x.note)
    elif x.cmd == "drop":
        drop(x.agent, x.gid, x.note)
    elif x.cmd == "replace":
        if x.domain not in DOMAINS:
            sys.exit(f"domain 只能是 {DOMAINS}")
        replace(x.agent, x.gids.split(","), x.text, x.domain, x.conf)
    elif x.cmd == "tick":
        tick()
    elif x.cmd == "show":
        show(x.agent)
    elif x.cmd == "archive-rounds":
        archive_rounds(x.agent, x.keep)


if __name__ == "__main__":
    main()
