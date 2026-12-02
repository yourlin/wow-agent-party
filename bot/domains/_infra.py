"""领域模块共用的小工具。"""
import threading
import time

import lib as _lib
from lib import log


def log_every_t(m, key, every, msg):
    k = "_le_" + key
    if time.time() - m.__dict__.get(k, 0) > every:
        m.__dict__[k] = time.time()
        log(m.a, msg)


# 从 brain.py 搬来（2026-12-02 理清领域依赖）。限频计时跨热更新保留（原来每次 brain 重载都清零）
_LOG_T = globals().get("_LOG_T") or {}
_LOG_LOCK = globals().get("_LOG_LOCK") or threading.Lock()


def log_every(a, key, secs, msg):
    """Same message key at most once per `secs` seconds (keeps repeated decisions out of run.log).
    2026-11-24：加锁——同一句「[P168/P382] 放弃去 …」同一秒写了 4–10 遍（几个线程同时读到旧时间戳）"""
    k = (getattr(a, "name", None) or getattr(a, "n", None) or id(a), key)
    with _LOG_LOCK:
        if time.time() - _LOG_T.get(k, 0) < secs:
            return
        _LOG_T[k] = time.time()
    _lib.log(a, msg)
