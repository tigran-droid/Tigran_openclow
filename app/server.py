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
from common import DAYS, github, load, save  # noqa: E402
import push  # noqa: E402

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".webmanifest": "application/manifest+json", ".png": "image/png", ".svg": "image/svg+xml", ".woff2": "font/woff2"}
COOKIE, YEAR = "aotw", 365 * 86400


def password_ok(given):
    rec = load("password.json", None)
    if not rec:
        return False
    h = hashlib.pbkdf2_hmac("sha256", given.encode(), bytes.fromhex(rec["salt"]), rec["iterations"]).hex()
    return hmac.compare_digest(h, rec["hash"])


def sources():
    """sources.md as sections of links, without the notes and examples."""
    md = re.sub(r"<!--.*?-->", "", github("sources.md") or "", flags=re.S)
    out, cur = [], None
    names = {"1": "Blogs & news", "2": "YouTube channels", "3": "Podcasts", "5": "X accounts", "4": "One-time links"}
    for line in md.splitlines():
        m = re.match(r"^## (\d)\.", line)
        if m:
            cur = {"name": names.get(m.group(1), line[3:].strip()), "links": [], "paused": m.group(1) == "5"}
            out.append(cur)
        elif re.match(r"^###", line):
            cur = None
        elif cur is not None:
            m = re.match(r"^-\s+(\S+)", line.strip())
            if m:
                link = m.group(1)
                if not link.startswith("http"):
                    link = "https://x.com/" + link.lstrip("@")
                cur["links"].append(link)
    return [s for s in out if s["links"]]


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
            for f in sorted(os.listdir(DAYS) if os.path.isdir(DAYS) else [], reverse=True):
                if f.endswith(".json"):
                    d = json.load(open(os.path.join(DAYS, f), encoding="utf-8"))
                    days.append({"day": d["day"], "headline": d["news"][0]["title"] if d["news"] else "", "count": len(d["news"])})
            return self.send(200, days)
        m = re.fullmatch(r"/api/day/(\d{4}-\d{2}-\d{2})", path)
        if m:
            f = os.path.join(DAYS, m.group(1) + ".json")
            return self.send(200, json.load(open(f, encoding="utf-8"))) if os.path.exists(f) else self.send(404, {"error": "no brief that day"})
        if path == "/api/sources":
            return self.send(200, sources())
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
        return self.send(404, {"error": "not found"})


if __name__ == "__main__":
    os.makedirs(DAYS, exist_ok=True)
    push.public_key()
    ThreadingHTTPServer(("127.0.0.1", 8790), Handler).serve_forever()
