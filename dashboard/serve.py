#!/usr/bin/env python3
"""Serve the generated dashboard (index.html + assets/) over HTTP for CloudFront.

Read-only, stdlib only. poll.py keeps writing index.html; this just serves it.

Exposed:  /  (and /index.html)  -> dashboard/index.html
          /assets/<file>         -> dashboard/assets/<file>
Anything else (state.json, logs, .venv, item_cache.json, ...) -> 404.

Settings (from <repo>/.env, real environment variables win):
  WOW_DASH_BIND           bind address (default 127.0.0.1; set to the instance's private IP for CloudFront)
  WOW_DASH_PORT           port (default 8790)
  WOW_DASH_ORIGIN_SECRET  if set, every request must carry header X-Origin-Verify with this value
                          (CloudFront adds it as an origin custom header), otherwise 403.

Run:  python3 dashboard/serve.py
"""
import hmac
import mimetypes

mimetypes.add_type("image/webp", ".webp")   # 战况室地图；部分系统的 mime 表里没有 webp
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
INDEX = os.path.join(HERE, "index.html")
LIVE = os.path.join(HERE, "live.json")     # bot/livelog.py：每个角色最近的动作，每秒更新


def load_env():
    env = {}
    try:
        with open(os.path.join(os.path.dirname(HERE), ".env"), encoding="utf-8") as f:
            for ln in f:
                ln = ln.strip()
                if ln and not ln.startswith("#") and "=" in ln:
                    k, v = ln.split("=", 1)
                    env[k.strip()] = v.strip()
    except OSError:
        pass
    env.update({k: v for k, v in os.environ.items() if k.startswith("WOW_DASH_")})
    return env


ENV = load_env()
BIND = ENV.get("WOW_DASH_BIND") or "127.0.0.1"
PORT = int(ENV.get("WOW_DASH_PORT") or 8790)
SECRET = ENV.get("WOW_DASH_ORIGIN_SECRET", "")

SEC_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Cross-Origin-Resource-Policy": "same-origin",
}


def resolve(path):
    """Map a URL path to a file inside the allow-list, or None."""
    path = unquote(urlsplit(path).path)
    if path in ("/", "/index.html"):
        return INDEX
    if path == "/live.json":
        return LIVE
    if path.startswith("/assets/"):
        rel = path[len("/assets/"):]
        if rel.startswith("v/"):
            # assets/v/<version>/js/x.js: the version is only a cache key (CloudFront ignores query strings)
            rel = rel.split("/", 2)[2] if rel.count("/") >= 2 else ""
        full = os.path.realpath(os.path.join(ASSETS, rel))
        if full.startswith(os.path.realpath(ASSETS) + os.sep) and os.path.isfile(full):
            return full
    return None


class Handler(BaseHTTPRequestHandler):
    server_version = "wowdash"
    sys_version = ""

    def _send(self, code, body=b"", ctype="text/plain; charset=utf-8", extra=None, head=False):
        self.send_response(code)
        for k, v in {**SEC_HEADERS, **(extra or {})}.items():
            self.send_header(k, v)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if not head:
            self.wfile.write(body)

    def _serve(self, head):
        if SECRET and not hmac.compare_digest(self.headers.get("X-Origin-Verify", ""), SECRET):
            return self._send(403, b"forbidden\n", head=head)
        f = resolve(self.path)
        if not f:
            return self._send(404, b"not found\n", head=head)
        try:
            with open(f, "rb") as fh:
                body = fh.read()
        except OSError:
            return self._send(404, b"not found\n", head=head)
        ctype = mimetypes.guess_type(f)[0] or "application/octet-stream"
        if ctype.startswith("text/"):
            ctype += "; charset=utf-8"
        # index.html is regenerated every ~10 s; icons never change once written.
        cache = "no-store" if f in (INDEX, LIVE) else "public, max-age=86400"
        self._send(200, body, ctype, {"Cache-Control": cache}, head=head)

    def do_GET(self):  # noqa: N802
        self._serve(head=False)

    def do_HEAD(self):  # noqa: N802
        self._serve(head=True)

    def _deny(self):
        self._send(405, b"method not allowed\n", extra={"Allow": "GET, HEAD"})

    do_POST = do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _deny  # noqa: N815

    def log_message(self, fmt, *args):
        sys.stderr.write("[%s] %s %s\n" % (self.log_date_time_string(), self.address_string(), fmt % args))


def main():
    if BIND not in ("127.0.0.1", "localhost") and not SECRET:
        raise SystemExit("refusing to bind %s without WOW_DASH_ORIGIN_SECRET" % BIND)
    srv = ThreadingHTTPServer((BIND, PORT), Handler)
    print("serving dashboard on http://%s:%d (origin secret %s)" % (BIND, PORT, "on" if SECRET else "off"), flush=True)
    srv.serve_forever()


if __name__ == "__main__":
    main()
