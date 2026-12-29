#!/usr/bin/env python3
"""Chris's news app: the page and its small API, on 127.0.0.1:8790 behind Caddy.

The page shell (HTML, script, icons, service worker) is public so the browser
can install it; every bit of content comes from /api/*. With no password set
the API is open to anyone with the link. Once set_password.py has set one, the
API needs the login cookie that /api/login gives for it. Only a hash of the
password and of each session token is stored.
"""
import hashlib, hmac, json, os, re, secrets, sys, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DAYS, STATE, github, load, save  # noqa: E402
import push  # noqa: E402
from rawdata import DATA  # noqa: E402

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".webmanifest": "application/manifest+json", ".png": "image/png", ".svg": "image/svg+xml", ".woff2": "font/woff2", ".mp4": "video/mp4", ".jpg": "image/jpeg", ".vtt": "text/vtt; charset=utf-8"}
COOKIE, YEAR = "aotw", 365 * 86400
SHOWN = 10


def password_ok(given):
    rec = load("password.json", None)
    if not rec:
        return False
    h = hashlib.pbkdf2_hmac("sha256", given.encode(), bytes.fromhex(rec["salt"]), rec["iterations"]).hex()
    return hmac.compare_digest(h, rec["hash"])


class Handler(BaseHTTPRequestHandler):
    server_version = "aotw"

    def log_message(self, fmt, *args):
        pass  # no access log: nothing personal is written down

    def send(self, code, body=b"", ctype="application/json", headers=()):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Robots-Tag", "noindex, nofollow")
        for k, v in headers:
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def send_part(self, file):
        """A video, or the piece of it the player asks for (iPhones insist on pieces)."""
        size = os.path.getsize(file)
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        start, end = 0, size - 1
        if m and (m.group(1) or m.group(2)):
            if m.group(1):
                start, end = int(m.group(1)), min(int(m.group(2) or end), end)
            else:
                start = max(0, size - int(m.group(2)))
            if start > end:
                return self.send(416, b"", "video/mp4", [("Content-Range", f"bytes */{size}")])
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        else:
            self.send_response(200)
        for k, v in (("Content-Type", "video/mp4"), ("Content-Length", str(end - start + 1)), ("Accept-Ranges", "bytes"), ("Cache-Control", "max-age=86400"), ("X-Robots-Tag", "noindex, nofollow")):
            self.send_header(k, v)
        self.end_headers()
        left = end - start + 1
        try:
            with open(file, "rb") as f:
                f.seek(start)
                while left > 0:
                    piece = f.read(min(262144, left))
                    if not piece:
                        break
                    self.wfile.write(piece)
                    left -= len(piece)
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True  # the viewer closed or jumped ahead

    def session(self):
        if not load("password.json", None):
            return True  # no password set (Tigran's choice, 28 Dec 2026): the app is open to anyone with the link
        m = re.search(rf"(?:^|;\s*){COOKIE}=([A-Za-z0-9_-]+)", self.headers.get("Cookie", ""))
        if not m:
            return False
        h = hashlib.sha256(m.group(1).encode()).hexdigest()
        return h in load("sessions.json", {})

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(min(n, 65536)) or b"{}")

    def do_GET(self):
        path = self.path.split("?")[0]
        if not path.startswith("/api/"):
            name = "index.html" if path in ("/", "") else path.lstrip("/")
            file = os.path.normpath(os.path.join(STATIC, name))
            if not file.startswith(STATIC) or not os.path.isfile(file):
                return self.send(404, b"not found", "text/plain")
            if name.endswith(".mp4"):
                return self.send_part(file)
            cache = "no-cache" if name in ("index.html", "sw.js", "app.js", "dust.js", "manifest.webmanifest") else "max-age=86400"
            with open(file, "rb") as f:
                return self.send(200, f.read(), TYPES.get(os.path.splitext(file)[1], "application/octet-stream"),
                                 [("Cache-Control", cache)])
        if path == "/api/push/key":
            return self.send(200, {"key": push.public_key()})
        if not self.session():
            return self.send(401, {"error": "login"})
        if path == "/api/days":
            days = []
            # The app shows the last ten briefs; older files stay in the folder.
            files = sorted((f for f in os.listdir(DAYS) if f.endswith(".json")) if os.path.isdir(DAYS) else [], reverse=True)[:SHOWN]
            for f in files:
                d = json.load(open(os.path.join(DAYS, f), encoding="utf-8"))
                days.append({"day": d["day"], "headline": d["news"][0]["title"] if d["news"] else "", "titles": [n["title"] for n in d["news"]]})
            return self.send(200, days)
        m = re.fullmatch(r"/api/day/(\d{4}-\d{2}-\d{2})", path)
        if m:
            f = os.path.join(DAYS, m.group(1) + ".json")
            return self.send(200, json.load(open(f, encoding="utf-8"))) if os.path.exists(f) else self.send(404, {"error": "no brief that day"})
        if path == "/api/sources":
            return self.send(200, load("sources.json", {"checked_at": "", "sources": []}))
        m = re.fullmatch(r"/api/logo/([a-z0-9-]+\.(?:png|jpg|webp))", path)
        if m:
            f = os.path.join(STATE, "logos", m.group(1))
            if not os.path.isfile(f):
                return self.send(404, {"error": "no logo"})
            with open(f, "rb") as fh:
                return self.send(200, fh.read(), {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}[f.rsplit(".", 1)[1]], [("Cache-Control", "private, max-age=86400")])
        if path == "/api/data":
            return self.send(200, sorted((f[:-5] for f in os.listdir(DATA) if f.endswith(".json")), reverse=True) if os.path.isdir(DATA) else [])
        m = re.fullmatch(r"/api/data/(\d{4}-\d{2}-\d{2})(?:/(\d+))?", path)
        if m:
            f = os.path.join(DATA, m.group(1) + ".json")
            if not os.path.exists(f):
                return self.send(404, {"error": "nothing kept for that day"})
            items = json.load(open(f, encoding="utf-8"))["items"]
            if m.group(2):  # one item with its full text
                return self.send(200, items[int(m.group(2))]) if int(m.group(2)) < len(items) else self.send(404, {"error": "not found"})
            brief, used = os.path.join(DAYS, m.group(1) + ".json"), set()
            if os.path.exists(brief):
                used = {n["url"] for n in json.load(open(brief, encoding="utf-8"))["news"]}
            return self.send(200, {"day": m.group(1), "items": [{k: v for k, v in i.items() if k != "text"} | {"used": i["url"] in used} for i in items]})
        if path == "/api/prompt":
            return self.send(200, {"text": github("SYSTEM.md") or "The prompt could not be loaded from GitHub just now."})
        return self.send(404, {"error": "not found"})

    def do_POST(self):
        path = self.path.split("?")[0]
        if path == "/api/login":
            try:
                given = str(self.body().get("password", ""))
            except ValueError:
                given = ""
            if not password_ok(given):
                time.sleep(1.5)  # slows down guessing
                return self.send(401, {"error": "wrong password"})
            token = secrets.token_urlsafe(32)
            sessions = load("sessions.json", {})
            sessions[hashlib.sha256(token.encode()).hexdigest()] = int(time.time())
            save("sessions.json", sessions)
            return self.send(200, {"ok": True}, headers=[("Set-Cookie", f"{COOKIE}={token}; Path=/; Max-Age={YEAR}; HttpOnly; Secure; SameSite=Strict")])
        if not self.session():
            return self.send(401, {"error": "login"})
        if path == "/api/push/subscribe":
            sub = self.body()
            if not isinstance(sub, dict) or not str(sub.get("endpoint", "")).startswith("https://"):
                return self.send(400, {"error": "bad subscription"})
            subs = [s for s in load("subscriptions.json", []) if s.get("endpoint") != sub["endpoint"]]
            save("subscriptions.json", subs + [{"endpoint": sub["endpoint"], "keys": sub.get("keys", {})}])
            return self.send(200, {"ok": True, "devices": len(subs) + 1})
        if path == "/api/push/unsubscribe":
            gone = str(self.body().get("endpoint", ""))
            save("subscriptions.json", [s for s in load("subscriptions.json", []) if s.get("endpoint") != gone])
            return self.send(200, {"ok": True})
        return self.send(404, {"error": "not found"})


if __name__ == "__main__":
    os.makedirs(DAYS, exist_ok=True)
    push.public_key()
    ThreadingHTTPServer(("127.0.0.1", 8790), Handler).serve_forever()
