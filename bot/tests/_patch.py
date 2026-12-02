"""测试里替换函数用这里的 patch_fn（docs/bot-domain-split.md）。

函数搬进领域模块后，brain.py 里同名的只是转发函数；领域模块之间直接调用定义它的模块（例如 _DOM_common_helpers.f），
所以 `mock.patch.object(brain, "f")` 只替换了 brain 上的转发，领域代码看不到。
patch_fn("f", ...) 同时替换 brain 上的名字、定义 f 的领域模块，以及所有直接 import 了它的领域模块里的同名绑定。
用法和 mock.patch.object 一样：
    with patch_fn("_recent_deaths_near", return_value=2): ...
    self.pats = [patch_fn("_overcap_near", return_value=[])]; [p.start() for p in self.pats]
"""
import contextlib
import re
import sys
from unittest import mock


def _targets(name):
    import brain
    out = [brain]
    src = open(brain.__file__).read()
    m = re.search(rf"def {re.escape(name)}\(\*a, \*\*k\):  # 已搬到 (domains/[\w/]+)\.py", src)
    if m:
        out.append(sys.modules[m.group(1).replace("/", ".")])
    for mn, mod in list(sys.modules.items()):
        if mn.startswith("domains.") and mod is not None and mod not in out \
                and getattr(mod, name, None) is not None and callable(getattr(mod, name)):
            out.append(mod)
    return out


class _Multi(contextlib.ExitStack):
    def __init__(self, name, kw):
        super().__init__()
        self._name, self._kw = name, kw
        self.mock = None

    def start(self):
        self.__enter__()
        return self.mock

    def stop(self):
        self.close()

    def __enter__(self):
        super().__enter__()
        first = None
        for t in _targets(self._name):
            if first is None:
                first = self.enter_context(mock.patch.object(t, self._name, **self._kw))
            else:
                self.enter_context(mock.patch.object(t, self._name, first))   # 所有位置用同一个 mock
        self.mock = first
        return first


def patch_fn(name, **kw):
    return _Multi(name, kw)
