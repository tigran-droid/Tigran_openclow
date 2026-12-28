"""Shared paths and readers for Chris's news app (server only)."""
import json, os, re, time, urllib.request

STATE = os.environ.get("AOTW_APP_STATE", "/var/lib/aotw-app")
DAYS = os.path.join(STATE, "days")
LAST_SENT = "/root/brief/last-sent"
RAW = "https://raw.githubusercontent.com/tigran-droid/Tigran_openclow/main/"
SITE = "https://2-28-22-143.sslip.io"


def load(name, default):
    try:
        with open(os.path.join(STATE, name), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save(name, data):
    path = os.path.join(STATE, name)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.chmod(path + ".tmp", 0o600)
    os.replace(path + ".tmp", path)


_cache = {}


def github(path, max_age=600):
    """A file from the agent's public repo, cached for a few minutes. None if missing."""
    hit = _cache.get(path)
    if hit and time.time() - hit[0] < max_age:
        return hit[1]
    try:
        req = urllib.request.Request(RAW + path + f"?nocache={int(time.time())}", headers={"User-Agent": "aotw-app"})
        with urllib.request.urlopen(req, timeout=20) as r:
            text = r.read().decode("utf-8", "replace")
    except Exception:
        text = None
    _cache[path] = (time.time(), text)
    return text


def news_from_github(day):
    """The day's news with source links, as the agent saved it in news/<day>.md."""
    md = github(f"news/{day}.md", max_age=300)
    if not md:
        return []
    items = []
    for block in re.split(r"(?m)^##\s+", md)[1:]:
        lines = [l.strip() for l in block.strip().splitlines() if l.strip()]
        url = next((m.group(0) for l in lines if re.match(r"^\**Source", l) for m in [re.search(r"https?://\S+", l)] if m), "")
        text = " ".join(l for l in lines[1:] if not re.match(r"^\**Source", l))
        items.append({"title": lines[0] if lines else "", "summary": text, "url": url})
    return items
