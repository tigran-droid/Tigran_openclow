#!/usr/bin/env python3
"""Look at every source in sources.md and note how it is doing, for the app's
Sources page. Runs every four hours (aotw-sources.timer).

It asks the source itself (its feed, or its page when it has no feed), so the
status is what is true now: when it last published, how often, and whether it
answers at all. It does not use Supadata or any paid service.
"""
import datetime, email.utils, html, os, re, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import STATE, github, save  # noqa: E402

LOGOS = os.path.join(STATE, "logos")

UA = {"User-Agent": "Mozilla/5.0 (content-agent collector)"}
NOW = datetime.datetime.now(datetime.timezone.utc)
QUIET_AFTER = 14  # days without anything new
SECTIONS = {"1": "Blogs and news", "2": "YouTube channels", "3": "Podcasts", "5": "X accounts"}
HOW = {"1": "The agent reads the full text of each new article.",
       "2": "The agent reads the full transcript of each new video.",
       "3": "The agent reads the transcript, or the show notes if there is none.",
       "5": "The agent reads each new post, without reposts and one-liners."}
# Only where the source's own page gives no name or description.
KNOWN = {"oneusefulthing.org": ("One Useful Thing", None),
         "technologyreview.com": ("MIT Technology Review", "The AI coverage of MIT's technology magazine."),
         "anthropic.com": ("Anthropic", "News from the company that makes Claude."),
         "karpathy.bearblog.dev": ("Andrej Karpathy's blog", "AI researcher, founding member of OpenAI, formerly head of AI at Tesla."),
         "openai.com": ("OpenAI", "News from the company that makes ChatGPT."),
         "ben-evans.com": ("Benedict Evans", "Essays on technology and what it changes, by an independent analyst."),
         "x:karpathy": ("Andrej Karpathy", "AI researcher, founding member of OpenAI, formerly head of AI at Tesla."),
         "x:sama": ("Sam Altman", "Chief executive of OpenAI."),
         "x:emollick": ("Ethan Mollick", "Wharton professor who studies AI at work. Also writes One Useful Thing.")}


def get(url, tries=2):
    for n in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=25) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            if n == tries - 1:
                raise
            time.sleep(3)


def meta(page, name):
    m = (re.search(rf'<meta[^>]+(?:name|property)="{name}"[^>]+content="([^"]*)"', page)
         or re.search(rf'<meta[^>]+content="([^"]*)"[^>]+(?:name|property)="{name}"', page))
    return html.unescape(m.group(1)).strip() if m else ""


def logo(key, page_url, picture=""):
    """Keep the source's own picture (channel or profile photo, site icon) in
    logos/, so the page never loads it from someone else's server. Looked up
    once a week; the old one stays if a new one cannot be had."""
    name = re.sub(r"[^a-z0-9]+", "-", key.lower()).strip("-")
    os.makedirs(LOGOS, exist_ok=True)
    have = next((f for f in os.listdir(LOGOS) if f.rsplit(".", 1)[0] == name), None)
    if have and time.time() - os.path.getmtime(os.path.join(LOGOS, have)) < 7 * 86400:
        return have
    site = "{0.scheme}://{0.netloc}".format(urllib.parse.urlsplit(page_url))
    tries = [picture] if picture else []
    if not picture:
        try:
            tags = re.findall(r"<link\b[^>]+>", get(site, 1))
            for rel in ("apple-touch-icon", "icon"):
                tries += [urllib.parse.urljoin(site, html.unescape(m.group(1))) for t in tags if re.search(rf'rel="[^"]*{rel}', t) for m in [re.search(r'href="([^"]+)"', t)] if m]
        except Exception:
            pass
        tries += [site + "/apple-touch-icon.png", f"https://www.google.com/s2/favicons?sz=128&domain={urllib.parse.urlsplit(site).netloc}"]
    for url in tries:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=15) as r:
                data = r.read(600_000)
        except Exception:
            continue
        ext = "png" if data[:4] == b"\x89PNG" else "jpg" if data[:2] == b"\xff\xd8" else "webp" if data[8:12] == b"WEBP" else None
        if ext and len(data) > 300:
            if have:
                os.remove(os.path.join(LOGOS, have))
            with open(os.path.join(LOGOS, f"{name}.{ext}"), "wb") as f:
                f.write(data)
            return f"{name}.{ext}"
    return have or ""


def bluesky(link):
    """(profile, posts) from Bluesky's free public API."""
    import json
    api, who = "https://public.api.bsky.app/xrpc/app.bsky.", link.rstrip("/").split("/")[-1]
    feed = json.loads(get(f"{api}feed.getAuthorFeed?filter=posts_and_author_threads&limit=100&actor={who}"))["feed"]
    posts = [(when(r["post"]["record"]["createdAt"]), " ".join(r["post"]["record"].get("text", "").split())[:140],
              f"https://bsky.app/profile/{who}/post/{r['post']['uri'].split('/')[-1]}") for r in feed if "reason" not in r]
    return json.loads(get(f"{api}actor.getProfile?actor={who}")), sorted((p for p in posts if p[1]), reverse=True)


def when(text):
    text = text.strip()
    try:
        d = datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        try:
            d = email.utils.parsedate_to_datetime(text)
        except (TypeError, ValueError):
            return None
    return d if d.tzinfo else d.replace(tzinfo=datetime.timezone.utc)


def entries(feed):
    """(date, title, link) for every item of an RSS or Atom feed, newest first."""
    out = []
    for block in re.findall(r"<(?:item|entry)[ >].*?</(?:item|entry)>", feed, re.S):
        title = re.search(r"<title[^>]*>(.*?)</title>", block, re.S)
        date = re.search(r"<(?:pubDate|published|updated|dc:date)>([^<]+)<", block)
        link = re.search(r"<link>\s*(?:<!\[CDATA\[)?([^<\]\s]+)", block) or re.search(r'<link[^>]+href="([^"]+)"', block)
        d = when(date.group(1)) if date else None
        if title and d and link:
            t = re.sub(r"^\s*<!\[CDATA\[|\]\]>\s*$", "", title.group(1))
            out.append((d, html.unescape(html.unescape(re.sub(r"<[^>]+>", "", t))).strip(), html.unescape(link.group(1))))
    return sorted(out, reverse=True)


def page_entries(page, link):
    """For a news page without a feed (Anthropic): each <time> with a date is
    followed by the story's own link and heading (or its picture's text)."""
    base, out, seen = urllib.parse.urlsplit(link), [], set()
    page = page.split("<script", 1)[0] + "".join(re.findall(r"</script>(.*?)(?=<script|$)", page, re.S))
    spots = list(re.finditer(r"<time[^>]*>\s*([A-Z][a-z]{2})[a-z]* (\d{1,2}), (\d{4})\s*</time>", page))
    for n, m in enumerate(spots):
        end = spots[n + 1].start() if n + 1 < len(spots) else m.end() + 3000
        part = page[m.end():end]
        opened = page.rfind("<a ", 0, m.start())  # the date can also sit inside the story's link
        if opened > page.rfind("</a>", 0, m.start()):
            part = page[opened:end]
        href = re.search(r'href="(/[a-z0-9/-]+)"', part)
        head = re.search(r"<h\d[^>]*>(.*?)</h\d>", part, re.S) or re.search(r'<img alt="([^"]{8,})"', part) or re.search(r'<span[^>]*title[^>]*>(.*?)</span>', part, re.S)
        if not href or not head or href.group(1) in seen:
            continue
        seen.add(href.group(1))
        d = datetime.datetime.strptime(" ".join(m.groups()), "%b %d %Y").replace(tzinfo=datetime.timezone.utc)
        out.append((d, html.unescape(re.sub(r"<[^>]+>", "", head.group(1))).strip(), f"{base.scheme}://{base.netloc}{href.group(1)}"))
    return sorted(out, reverse=True)


def check(section, link, feeds):
    host = urllib.parse.urlsplit(link).netloc.lower().removeprefix("www.")
    row = {"section": SECTIONS[section], "link": link, "how": HOW[section], "name": host, "about": "", "latest": [], "month": 0, "capped": False, "logo": "",
           "type": {"1": "Articles", "2": "YouTube channel", "3": "Podcast", "5": "X account"}[section]}
    if section == "5":
        handle = link.rstrip("/").split("/")[-1].lstrip("@")
        row["name"], row["about"] = KNOWN.get("x:" + handle.lower(), ("@" + handle, ""))
        # twitterapi.io closed on 19 Dec 2026 (HTTP 410). Remove this when the collector has a new provider.
        # X gives no pictures without an account; two of them have a public one elsewhere.
        photo = {"karpathy": "https://github.com/karpathy.png?size=200", "emollick": "bsky:emollick.bsky.social"}.get(handle.lower(), "")
        if photo.startswith("bsky:"):
            try:
                import json
                photo = json.loads(get("https://public.api.bsky.app/xrpc/app.bsky.actor.getProfile?actor=" + photo[5:])).get("avatar", "")
            except Exception:
                photo = ""
        row["logo"] = logo("x-" + handle, link, photo) if photo else ""
        return row | {"status": "Paused", "note": "The service we read X through closed on 19 December 2026. It starts again when there is a new one."}
    row["name"], row["about"] = KNOWN.get(host, (host, ""))
    row["about"] = row["about"] or ""
    try:
        if host == "bsky.app":
            who, items = bluesky(link)
            row |= {"name": f"{who.get('displayName') or who['handle']} on Bluesky", "about": who.get("description", ""), "how": "The agent reads each new post, without reposts and one-liners.", "type": "Bluesky account"}
            row["logo"] = logo("bsky-" + who["handle"], link, who.get("avatar", "").replace("/avatar/", "/avatar_thumbnail/"))
        elif section == "2":
            page = get(link.rstrip("/") + "/videos")
            row["name"] = meta(page, "og:title") or "@" + link.rstrip("/").split("@")[-1]
            row["about"] = meta(page, "og:description")
            row["logo"] = logo("yt-" + link.rstrip("/").split("@")[-1], link, meta(page, "og:image"))
            cid = re.search(r'"(?:externalId|channelId)":"(UC[\w-]{22})"', page)
            items = entries(get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid.group(1)}"))
        else:
            if not row["about"]:
                try:
                    row["about"] = meta(get(link), "description")
                except Exception:
                    pass
            row["logo"] = logo(host, link, "https://github.com/karpathy.png?size=200" if "karpathy" in host else "")
            feed = feeds.get(link.rstrip("/"))
            items = entries(get(feed)) if feed else page_entries(get(link), link)
        if not items:
            raise ValueError("answered, but no dated items were found")
    except Exception as e:
        print(f"{link}: {type(e).__name__}: {str(e)[:120]}", file=sys.stderr)
        return row | {"status": "Not reachable", "note": "It did not answer at the last check. We try again every four hours."}
    row["about"] = " ".join(row["about"].split())[:220]
    row["month"] = sum((NOW - d).days < 30 for d, _, _ in items)
    row["capped"] = row["month"] >= len(items)  # a feed holds only its newest items
    row["latest"] = [{"date": d.date().isoformat(), "title": t[:160], "url": u} for d, t, u in items[:3]]
    age = (NOW - items[0][0]).days
    return row | ({"status": "Active", "note": ""} if age < QUIET_AFTER
                  else {"status": "Quiet", "note": f"It works, but nothing new came out in {age} days."})


def main():
    md, known = github("sources.md", 0), github("state/feeds.md", 0) or ""
    if not md:
        sys.exit("sources.md could not be read; the last check stays")
    feeds = {a.rstrip("/"): b for a, b in re.findall(r"(?m)^- (\S+) => (\S+)", known)}
    todo, cur = [], None
    for line in re.sub(r"<!--.*?-->", "", md, flags=re.S).splitlines():
        head, item = re.match(r"^## (\d)\.", line), re.match(r"^-\s+(\S+)", line.strip())
        if head or line.startswith("#"):
            cur = head.group(1) if head and head.group(1) in SECTIONS else None
        elif item and cur:
            link = item.group(1)
            todo.append((cur, link if link.startswith("http") else "https://x.com/" + link.lstrip("@")))
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(lambda t: check(*t, feeds), todo))
    save("sources.json", {"checked_at": NOW.strftime("%Y-%m-%dT%H:%MZ"), "sources": rows})
    for r in rows:
        print(r["status"].ljust(14), r["name"][:40].ljust(41), r["month"], r["latest"][0]["date"] if r["latest"] else "-")


if __name__ == "__main__":
    main()
