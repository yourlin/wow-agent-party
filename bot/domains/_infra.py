"""领域模块共用的小工具。"""
import time

from lib import log


def log_every_t(m, key, every, msg):
    k = "_le_" + key
    if time.time() - m.__dict__.get(k, 0) > every:
        m.__dict__[k] = time.time()
        log(m.a, msg)
