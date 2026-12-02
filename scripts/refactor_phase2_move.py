"""阶段 2（docs/bot-domain-split.md）：把 tactics.py 里的水域区域和溺水 / 上岸代码搬进领域包。

一次性脚本，在仓库根目录运行。
- 「# P394：Redridge 的 Lake Everstill」到「# 用户 2026-11-21「进战延迟」」之前 -> bot/domains/world/zones.py
- 「# ---------------- drowning guard」到「WARRIOR_HEAL_BONUS =」之前 -> bot/domains/survival/water.py
  （其中 log_every_t 是通用工具，放进 bot/domains/_infra.py）
- tactics.py 原位置换成 import，模块末尾加 __getattr__：T.breath_guard、T.WET_OK 这类外部访问转发到新模块，
  外部调用方一个都不用改；tactics 自己内部用到的名字改成 _ZN.x / _SW.x。
"""
import re

T = "bot/tactics.py"
src = open(T).read().split("\n")


def find(prefix, start=0):
    for i in range(start, len(src)):
        if src[i].startswith(prefix):
            return i
    raise SystemExit(f"not found: {prefix}")


a0 = find("# P394：Redridge 的 Lake Everstill")
a1 = find("# 用户 2026-11-21「进战延迟」", a0)
b0 = find("# ---------------- drowning guard", a1)
b1 = find("WARRIOR_HEAL_BONUS =", b0)
zones = src[a0:a1]
water = src[b0:b1]

# log_every_t 拆出去
le0 = next(i for i, ln in enumerate(water) if ln.startswith("def log_every_t("))
le1 = le0 + 1
while le1 < len(water) and (water[le1].startswith(" ") or not water[le1].strip()):
    le1 += 1
logfn = water[le0:le1]
water = water[:le0] + water[le1:]


def top_names(lines):
    out = []
    for ln in lines:
        mo = re.match(r"^(def |class )?([A-Za-z_][A-Za-z0-9_]*)\s*[(=:]", ln)
        if mo and not ln.startswith((" ", "#")):
            out.append(mo.group(2))
    return sorted(set(out))


zn, sw = top_names(zones), top_names(water)

ZHEAD = '''"""world 领域：水域区域（湖框）模型。从 tactics.py 搬来（docs/bot-domain-split.md 阶段 2），逻辑不变。
外部照旧用 T.in_wet_nogo / T.WET_NOGO / T.WET_OK 访问（tactics.__getattr__ 转发到这里）。"""
import time
'''
WHEAD = '''"""survival 领域：呼吸 / 溺水 / 上岸 / 潜水开箱。从 tactics.py 搬来（docs/bot-domain-split.md 阶段 2），逻辑不变。
外部照旧用 T.breath_guard / T._breath_pct 访问（tactics.__getattr__ 转发到这里）。
规则的编号、说明和参数见同目录 rules.py。"""
import math
import time

from lib import dist, log  # noqa: F401
from domains._infra import log_every_t
from domains.world.zones import *  # noqa: F401,F403
from domains.world.zones import _wet_box, _wet_ok  # noqa: F401
from domains.survival.rules import rule_param as _rp  # noqa: F401
'''
IHEAD = '''"""领域模块共用的小工具。"""
import time

from lib import log
'''
open("bot/domains/world/zones.py", "w").write(ZHEAD + "\n\n" + "\n".join(zones).rstrip() + "\n")
open("bot/domains/survival/water.py", "w").write(WHEAD + "\n\n" + "\n".join(water).rstrip() + "\n")
open("bot/domains/_infra.py", "w").write(IHEAD + "\n\n" + "\n".join(logfn).rstrip() + "\n")

rest = src[:a0] + ["# 水域区域（湖框）搬到 domains/world/zones.py（阶段 2）；外部访问经末尾 __getattr__ 转发", ""] \
    + src[a1:b0] + ["# 呼吸 / 溺水 / 上岸搬到 domains/survival/water.py（阶段 2）；外部访问经末尾 __getattr__ 转发", ""] \
    + src[b1:]
body = "\n".join(rest)
# tactics 内部对搬走名字的引用 -> 模块前缀（跳过注释和字符串里的不处理也无害：只替换作为标识符出现的）
moved = {n: "_ZN" for n in zn}
moved.update({n: "_SW" for n in sw})
out = []
for ln in body.split("\n"):
    code, sep, cmt = ln.partition("#")
    for n, mod in moved.items():
        code = re.sub(rf"(?<![\w.]){re.escape(n)}\b(?!\s*=[^=])", f"{mod}.{n}", code)
    out.append(code + sep + cmt)
body = "\n".join(out)
imp = ("import importlib as _ilD", )
anchor = body.index("import importlib as _ilD")
body = body[:anchor] + ("from domains import _infra as _INF  # noqa: E402\n"
                        "from domains._infra import log_every_t  # noqa: E402,F401\n"
                        "from domains.world import zones as _ZN  # noqa: E402\n"
                        "from domains.survival import water as _SW  # noqa: E402\n") + body[anchor:]
body = body.rstrip() + f'''


# ---------------- 阶段 2：搬走的名字转发到领域模块 ----------------
# 外部代码照旧写 T.breath_guard / T.in_wet_nogo / T.WET_OK[...] = ...，这里按名字转发到当前（热更新后）的模块。
_MOVED_ZN = {set(zn)!r}
_MOVED_SW = {set(sw)!r}


def __getattr__(name):
    if name in _MOVED_ZN:
        return getattr(_ZN, name)
    if name in _MOVED_SW:
        return getattr(_SW, name)
    raise AttributeError(f"module 'tactics' has no attribute {{name!r}}")
'''
open(T, "w").write(body)
print("zones:", zn)
print("water:", sw)
