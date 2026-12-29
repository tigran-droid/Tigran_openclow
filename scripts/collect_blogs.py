#!/usr/bin/env python3
"""
Deterministic blog collector for the content agent (section 1 of sources.md).

Why it exists: the agent used to do this by hand. It kept only the feed's short
blurb for half of the articles, and hardly ever noticed a new Anthropic article,
because that site has no feed.

What it does:
  - reads every link in section 1 of sources.md
  - finds the new articles: from the site's feed, or from its page if it has none
  - opens each new article and takes its FULL text
  - Bluesky profiles (https://bsky.app/profile/...) work too: their posts are
    read through Bluesky's free public API
  - prints one block per item, in the same shape as the other collectors

"New" means published in the last 50 hours and not handed over on an earlier
day. The day an item was first handed over is kept in STATE, so nothing is
missed when a site gives only a date without an hour, nothing comes twice, and
running it again on the same day gives the same result.

Usage:  python3 collect_blogs.py
        WINDOW_HOURS=200 DRY=1 python3 collect_blogs.py   (test, remembers nothing)
"""

import email.utils, html, json, os, re, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta

REPO_RAW = "https://raw.githubusercontent.com/tigran-droid/Tigran_openclow/main"
WINDOW_HOURS = int(os.environ.get("WINDOW_HOURS", "50"))
STATE = os.environ.get("BLOGS_STATE", "/root/.collect_blogs_seen.json")
DRY = bool(os.environ.get("DRY"))
MAX_PER_SOURCE = 8
MAX_WORDS = 5000          # a very long article is cut here, and says so
MIN_POST_WORDS = 12       # one-line posts carry nothing to write about
UA = {"User-Agent": "Mozilla/5.0 (content-agent collector)"}
NOW = datetime.now(timezone.utc)
TODAY = NOW.date().isoformat()


def log(msg):
    print(msg, file=sys.stderr)


def fetch(url, tries=3):
    for n in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            if n == tries - 1:
                raise
            time.sleep(2 * (n + 1))


def section_links(md):
    """The links in section 1. A line that starts with # is a paused source."""
    links, inside = [], False
    for line in re.sub(r"<!--.*?-->", "", md, flags=re.S).splitlines():
        if line.startswith("## "):
            inside = line.startswith("## 1")
        m = re.match(r"^-\s+(https?://\S+)", line.strip())
        if inside and m and m.group(1) not in links:
            links.append(m.group(1))
    return links


def when(text):
    text = text.strip()
    try:
        d = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        try:
            d = email.utils.parsedate_to_datetime(text)
        except (TypeError, ValueError):
            return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def plain(markup):
    markup = re.sub(r"<(script|style|noscript|svg|figure|nav|footer|form|button)\b.*?</\1>", " ", markup, flags=re.S | re.I)
    markup = re.sub(r"</(p|h\d|li|blockquote|div|section|tr)>|<br\s*/?>", "\n\n", markup, flags=re.I)
    text = html.unescape(re.sub(r"<[^>]+>", "", markup))
    lines = [" ".join(l.split()) for l in text.splitlines()]
    return re.sub(r"\n{2,}", "\n\n", "\n\n".join(l for l in lines if l)).strip()


def cdata(text):
    return re.sub(r"^\s*<!\[CDATA\[|\]\]>\s*$", "", text)


def feed_items(feed):
    out = []
    for block in re.findall(r"<(?:item|entry)[ >].*?</(?:item|entry)>", feed, re.S):
        title = re.search(r"<title[^>]*>(.*?)</title>", block, re.S)
        date = re.search(r"<(?:pubDate|published|dc:date|updated)>([^<]+)<", block)
        link = (re.search(r"<link>\s*(?:<!\[CDATA\[)?([^<\]\s]+)", block)
                or re.search(r'<link[^>]+rel="alternate"[^>]+href="([^"]+)"', block) or re.search(r'<link[^>]+href="([^"]+)"', block))
        body = re.search(r"<(?:content:encoded|content|description|summary)[^>]*>(.*?)</(?:content:encoded|content|description|summary)>", block, re.S)
        full = re.search(r"<content:encoded[^>]*>(.*?)</content:encoded>", block, re.S) or body
        d = when(date.group(1)) if date else None
        if title and link and d:
            text = cdata(full.group(1)) if full else ""
            out.append({"date": d, "title": plain(html.unescape(cdata(title.group(1)))), "url": html.unescape(link.group(1)),
                        "text": plain(text if "<" in text else html.unescape(text))})
    return out


def page_items(page, link):
    """A news page without a feed (Anthropic): each <time> with a date belongs
    to the link and heading next to it."""
    base, out, seen = urllib.parse.urlsplit(link), [], set()
    page = re.sub(r"<script\b.*?</script>", "", page, flags=re.S)
    spots = list(re.finditer(r"<time[^>]*>\s*([A-Z][a-z]{2})[a-z]* (\d{1,2}), (\d{4})\s*</time>", page))
    for n, m in enumerate(spots):
        end = spots[n + 1].start() if n + 1 < len(spots) else m.end() + 3000
        part, opened = page[m.end():end], page.rfind("<a ", 0, m.start())
        if opened > page.rfind("</a>", 0, m.start()):   # the date sits inside the article's own link
            part = page[opened:end]
        href = re.search(r'href="(/[a-z0-9/-]+)"', part)
        head = (re.search(r"<h\d[^>]*>(.*?)</h\d>", part, re.S) or re.search(r'<img alt="([^"]{8,})"', part)
                or re.search(r"<span[^>]*title[^>]*>(.*?)</span>", part, re.S))
        if href and head and href.group(1) not in seen:
            seen.add(href.group(1))
            out.append({"date": datetime.strptime(" ".join(m.groups()), "%b %d %Y").replace(tzinfo=timezone.utc),
                        "title": plain(head.group(1)), "url": f"{base.scheme}://{base.netloc}{href.group(1)}", "text": ""})
    return out


def bluesky_items(link):
    who = link.rstrip("/").split("/")[-1]
    api = ("https://public.api.bsky.app/xrpc/app.bsky.feed.getAuthorFeed?filter=posts_and_author_threads&limit=50&actor="
           + urllib.parse.quote(who))
    out = []
    for row in json.loads(fetch(api)).get("feed", []):
        if "reason" in row:                              # a repost is someone else's content
            continue
        post = row["post"]
        rec, text = post["record"], post["record"].get("text", "").strip()
        card = (post.get("embed") or {}).get("external") or {}
        if len(text.split()) < MIN_POST_WORDS:
            continue
        if card.get("title"):
            text += f"\n\nLinks to: {card['title']} ({card.get('uri', '')})"
        out.append({"date": when(rec["createdAt"]), "title": f"@{who} — post", "url": f"https://bsky.app/profile/{who}/post/{post['uri'].split('/')[-1]}",
                    "text": text, "post": True})
    return out


def article_text(url):
    page = fetch(url)
    page = re.sub(r"<(script|style)\b.*?</\1>", "", page, flags=re.S)
    spots = re.findall(r"<article\b.*?</article>", page, re.S) or re.findall(r"<main\b.*?</main>", page, re.S) or [page]
    body = max(spots, key=len)
    parts = [plain(p) for p in re.findall(r"<(?:p|h2|h3|li|blockquote)\b[^>]*>.*?</(?:p|h2|h3|li|blockquote)>", body, re.S)]
    out = []
    for p in parts:
        if p and p not in out:
            out.append(p)
    return "\n\n".join(out)


def find_feed(link):
    """state/feeds.md knows most feeds; otherwise the page names its own."""
    try:
        for a, b in re.findall(r"(?m)^- (\S+) => (\S+)", fetch(f"{REPO_RAW}/state/feeds.md?nocache={int(time.time())}")):
            if a.rstrip("/") == link.rstrip("/"):
                return b, None
    except Exception:
        pass
    page = fetch(link)
    for tag in re.findall(r"<link\b[^>]+>", page):
        href = re.search(r'href="([^"]+)"', tag)
        if href and re.search(r"application/(rss|atom)\+xml", tag):
            return urllib.parse.urljoin(link, html.unescape(href.group(1))), page
    return None, page


def collect(link):
    """(link, items, error) for one source, newest first, with full texts."""
    try:
        if "bsky.app/profile/" in link:
            found = bluesky_items(link)
        else:
            feed, page = find_feed(link)
            found = feed_items(fetch(feed)) if feed else page_items(page, link)
        if not found:
            raise ValueError("it answered, but no dated items were found")
    except Exception as e:
        return link, [], f"{type(e).__name__}: {str(e)[:100]}"
    fresh = [i for i in found if NOW - i["date"] <= timedelta(hours=WINDOW_HOURS) and SEEN.get(i["url"], TODAY) == TODAY]
    fresh = sorted(fresh, key=lambda i: i["date"], reverse=True)[:MAX_PER_SOURCE]
    for i in fresh:
        if not i.get("post"):
            try:
                text = article_text(i["url"])
                i["text"] = text if len(text) > len(i["text"]) else i["text"]
            except Exception as e:
                i["note"] = f"only the feed's own text, the page did not open ({type(e).__name__})"
        words = i["text"].split()
        if len(words) > MAX_WORDS:
            cut = i["text"]
            while len(cut.split()) > MAX_WORDS:
                cut = cut[:int(len(cut) * .9)]
            i["text"] = cut + f"\n\n[Cut here: the article has {len(words)} words.]"
    return link, fresh, None


try:
    with open(STATE, encoding="utf-8") as f:
        SEEN = json.load(f)
except (OSError, ValueError):
    SEEN = {}


def main():
    try:
        links = section_links(fetch(f"{REPO_RAW}/sources.md?nocache={int(time.time())}"))
    except Exception as e:
        print(f"<!-- COLLECTION FAILURE: blogs: sources.md could not be read ({e}) -->")
        sys.exit(1)
    log(f"blog collector: window={WINDOW_HOURS}h  sources={len(links)}")
    print(f"# Blog and Bluesky raw material — collected {NOW.isoformat()}")
    total, failed = 0, []
    with ThreadPoolExecutor(4) as pool:
        for link, items, error in pool.map(collect, links):
            log(f"{link}\n  + {len(items)} new" + (f"  ! {error}" if error else ""))
            if error:
                failed.append(f"{link} ({error})")
            for i in items:
                total += 1
                SEEN.setdefault(i["url"], TODAY)
                print(f"\n## {i['title']}\nSource: {i['url']}\nPublished: {i['date'].isoformat()}")
                print(f"Type: {'Bluesky post' if i.get('post') else 'blog article'} (new since the last run)")
                if i.get("note"):
                    print(f"Note: {i['note']}")
                print(f"\n{i['text'] or '[NO TEXT AVAILABLE]'}\n")
    print(f"\n<!-- blog collector done: {total} new item(s) from {len(links)} sources -->")
    if failed:
        print(f"<!-- COLLECTION FAILURE: blogs: could not read {'; '.join(failed)} -->")
    if not DRY:
        limit = (NOW - timedelta(days=30)).date().isoformat()
        with open(STATE + ".tmp", "w", encoding="utf-8") as f:
            json.dump({u: d for u, d in SEEN.items() if d > limit}, f)
        os.replace(STATE + ".tmp", STATE)
    log(f"DONE: {total} item(s), {len(failed)} source(s) failed")


if __name__ == "__main__":
    main()
