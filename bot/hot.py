"""Hot reload for decision modules.

Character threads never restart. Each loop calls tick_check(); when a watched module's
file changes it is compiled and reloaded in place, and threads pick up the new code on
their next call. A file that fails to compile or import is rejected, the module's
previous namespace is restored, and the old version keeps running.
"""
import importlib
import os
import py_compile
import threading
import time

_lock = threading.Lock()
_hot = None
SETTLE = 10.0    # 文件修改时间稳定这么多秒后才重载


class Hot:
    def __init__(self, modules, log=print, min_gap=2.0):
        self.mods = list(modules)
        self.log = log
        self.gap = min_gap
        self.last = 0.0
        self.mtime = {m.__name__: self._mt(m) for m in self.mods}
        self.version = {m.__name__: 1 for m in self.mods}

    @staticmethod
    def _mt(m):
        try:
            return os.path.getmtime(m.__file__)
        except OSError:
            return None

    def check(self):
        if time.time() - self.last < self.gap or not _lock.acquire(blocking=False):
            return []
        try:
            self.last = time.time()
            changed = []
            for m in self.mods:
                mt = self._mt(m)
                if mt is None or mt == self.mtime[m.__name__]:
                    continue
                if time.time() - mt < SETTLE:            # 第 24 轮：文件还在改（连发 7 版抓到半成品 → NameError）
                    continue
                self.mtime[m.__name__] = mt          # don't retry the same broken file every tick
                snap = dict(m.__dict__)
                try:
                    py_compile.compile(m.__file__, doraise=True)
                    importlib.reload(m)
                    self.version[m.__name__] += 1
                    changed.append(m.__name__)
                    self.log(f"[hot] {m.__name__} 已热更新 → v{self.version[m.__name__]}（角色未中断）")
                except Exception as ex:
                    m.__dict__.clear()
                    m.__dict__.update(snap)          # roll back to the last good namespace
                    self.log(f"[hot] {m.__name__} 更新失败，保留旧版本: {str(ex)[:160]}")
            return changed
        finally:
            _lock.release()


def install(hot):
    global _hot
    _hot = hot


def tick_check():
    if _hot is not None:
        _hot.check()
