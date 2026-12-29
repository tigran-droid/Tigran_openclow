"""What the agent collected on a day, before it summarised anything: the app's
Data page. Read from raw/<day>.md, which the agent saves to GitHub before it
starts writing, and kept as data/<day>.json in the state folder.

By hand:  python3 rawdata.py <YYYY-MM-DD> <file.md>...   (import saved files)
"""
import json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import STATE, github  # noqa: E402

DATA = os.path.join(STATE, "data")


def parse(md):
    """One entry per 'Source: <url>' line: the heading just above it is the
    title, 'Published:' may follow, and the text runs to the next entry."""
    lines, spots = md.splitlines(), []
    for i, line in enumerate(lines):
        m = re.match(r"^\W*(?:Source|URL|Link)\W*:\W*(https?://[^\s>)*]+)", line)
        if m:
            top = next((j for j in range(i - 1, max(-1, i - 7), -1) if re.match(r"^#{1,4} ", lines[j])), None)
            if top is not None and (not spots or top > spots[-1][1]):
                spots.append((top, i, m.group(1)))
    items, seen = [], set()
    for n, (top, src, url) in enumerate(spots):
        end = spots[n + 1][0] if n + 1 < len(spots) else len(lines)
        title, body = re.sub(r"^#{1,4}\s*", "", lines[top]).strip(), lines[src + 1:end]
        published = ""
        while body and (not body[0].strip() or re.match(r"^\W*[A-Z][A-Za-z ]{2,18}\W*:", body[0])):
            m = re.match(r"^\W*(?:Published|Date)\W*:\W*(.+)", body[0])
            published = m.group(1).strip() if m else published
            if not body[0].strip() and published:
                break
            body.pop(0)
        text = re.sub(r"<!--.*?-->", "", "\n".join(body), flags=re.S)
        text = re.sub(r"(?m)^(?:# .*|-{3,})\s*$", "", text)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        if url in seen:
            continue
        seen.add(url)
        kind = "YouTube video" if re.search(r"youtu\.?be", url) else "X post" if re.search(r"//(?:www\.)?(?:x|twitter)\.com", url) else "Bluesky post" if "//bsky.app/" in url else "Article"
        missing = text.startswith("[NO TRANSCRIPT") or not text
        if kind.endswith(" post"):
            who = re.search(r"\.com/([^/]+)|/profile/([^/.]+)", url)
            who = who.group(1) or who.group(2)
            first = " ".join(text.split())
            title = f"@{who}: " + (first[:110] + "…" if len(first) > 110 else first)
        items.append({"title": title, "url": url, "kind": kind, "published": published[:25],
                      "words": 0 if missing else len(text.split()), "text": "" if missing else text})
    return items


def store(day, items):
    os.makedirs(DATA, exist_ok=True)
    path = os.path.join(DATA, day + ".json")
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"day": day, "items": items}, f, ensure_ascii=False)
    os.replace(path + ".tmp", path)


def fetch(day):
    """Keep the day's raw file if the agent has saved it. Returns the number of items."""
    items = parse(github(f"raw/{day}.md", max_age=0) or "")
    if items:
        store(day, items)
    return len(items)


if __name__ == "__main__":
    got = parse("\n\n".join(open(f, encoding="utf-8", errors="replace").read() for f in sys.argv[2:]))
    if got:
        store(sys.argv[1], got)
    print(sys.argv[1], len(got), "items,", sum(i["words"] for i in got), "words,", sum(not i["words"] for i in got), "without text")
