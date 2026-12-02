"""阶段 1（docs/bot-domain-split.md）：把 brain.py 里 leader_tick / follower_tick 的包装链改成行为函数 + 优先级表。

一次性脚本，在仓库根目录运行：python scripts/refactor_phase1_unwrap.py
- 第一次定义的 leader_tick / follower_tick（主体）不动，作为表里的 final。
- 之后每个 `def leader_tick(...)  # noqa: F811 — 说明` 改名为 `_bh_<tag>`，tag 取自紧挨着的 `_leader_tick_raw_<tag> = leader_tick`；
  函数里的裸 `return` -> `return True`（接管本 tick），`return _leader_tick_raw_<tag>(m, party)` -> `return False`。
- 删掉 `_xxx_tick_raw_<tag> = xxx_tick` 这一行。
- 文件末尾追加 LEADER_BEHAVIORS / FOLLOWER_BEHAVIORS：后定义的包装在前（和原来包装链的执行顺序一致）。
"""
import ast
import re
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else "bot/brain.py"
src = open(PATH).read()
lines = src.split("\n")
tree = ast.parse(src)

edits = []          # (start_idx, end_idx_exclusive, new_lines)
chain = {"leader_tick": [], "follower_tick": []}
seen_main = set()
for n in tree.body:
    if not (isinstance(n, ast.FunctionDef) and n.name in chain):
        continue
    if n.name not in seen_main:
        seen_main.add(n.name)
        continue
    # 前面最近的 `_<name>_raw_<tag> = <name>`
    # tag 取自函数里的 `return _<name>_raw_<tag>(m, party)`；别名那一行可能在几十行之前（中间夹着辅助函数）
    body_txt = "\n".join(lines[n.lineno - 1:n.end_lineno])
    tags = set(re.findall(rf"_{n.name}_raw_([a-z0-9]+)\(m, party\)", body_txt))
    assert len(tags) == 1, f"line {n.lineno}: {tags}"
    tag = tags.pop()
    alias = [i for i, ln in enumerate(lines[:n.lineno])
             if re.match(rf"^_{n.name}_raw_{tag} = {n.name}\s*$", ln)]
    assert len(alias) == 1, f"alias for {tag}: {alias}"
    edits.append((alias[0], alias[0] + 1, []))
    desc = ""
    mo = re.search(r"#\s*noqa: F811\s*[—-]+\s*(.*)$", lines[n.lineno - 1])
    if mo:
        desc = mo.group(1).strip()
    kind = "l" if n.name == "leader_tick" else "f"
    fname = f"_bh_{kind}_{tag}"
    raw = f"_{n.name}_raw_{tag}"
    body = lines[n.lineno - 1:n.end_lineno]
    body[0] = f"def {fname}(m, party):" + (f"  # 行为：{desc}" if desc else "")
    out = []
    for ln in body:
        s = re.sub(rf"return {raw}\(m, party\)\s*$", "return False", ln)
        s = re.sub(r"^(\s*)return\s*$", r"\1return True", s)
        out.append(s)
    assert not any(raw in x for x in out), fname
    edits.append((n.lineno - 1, n.end_lineno, out))
    chain[n.name].append((fname, tag, desc))

for a, b, new in sorted(edits, key=lambda e: -e[0]):
    lines[a:b] = new


def table(name, main):
    items = [f'    _orch.B("{tag}", {fn}, desc={desc!r}),' for fn, tag, desc in reversed(chain[main])]
    items.append(f'    _orch.B("main", {main}, final=True),')
    return [f"{name} = ["] + items + ["]"]


lines += ["", "",
          "# ---------------- 行为优先级表（docs/bot-domain-split.md 阶段 1，替换原来的包装链）----------------",
          "# 排在前面的先问；第一个返回 True 的接管本 tick。顺序和原来包装链一致：最后包上去的一层最先运行。",
          "# 单独关掉某个行为：bot/behaviors.json {\"disabled\": [\"名字\"]}。"]
lines += table("LEADER_BEHAVIORS", "leader_tick")
lines += [""]
lines += table("FOLLOWER_BEHAVIORS", "follower_tick")
lines += [""]
open(PATH, "w").write("\n".join(lines))
print({k: [t for _, t, _ in v] for k, v in chain.items()})
