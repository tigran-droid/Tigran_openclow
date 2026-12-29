#!/usr/bin/env python3
"""Keep each sent brief for the app, and tell Chris's devices it is there.

Runs every two minutes (aotw-archive.timer). It never touches the agent:
deliver_and_verify.sh moves the parts into /root/brief/last-sent only after
Telegram confirmed the delivery, so a new last-sent is a brief that really
went out. Its parts are saved as days/<day>.json, and one push notification
goes to every device that turned notifications on. Running twice on the same
brief changes nothing (the parts' hash is kept). The morning email
(mailer.py) goes out the same way once set_email.py has turned it on.
"""
import datetime, glob, hashlib, json, os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import DAYS, LAST_SENT, load, news_from_github, save  # noqa: E402

PARTS = {"01-briefing": "briefing", "02-news": "news", "03-post1": "post1", "04-post2": "post2",
         "05-post3": "post3", "06-article": "article", "07-blog-ideas": "ideas"}


def body(text):
    """Drop the Telegram header line and divider: '[2/7] ... · 28 Dec' and '━━━'."""
    lines = text.strip().splitlines()
    while lines and (re.match(r"^\[\d+/\d+\]", lines[0]) or re.match(r"^[━─—=\-_]{3,}$", lines[0].strip()) or not lines[0].strip()):
        lines.pop(0)
    return "\n".join(lines).strip()


def news_from_telegram(text):
    """'▸ Headline' followed by its lines: the news as Telegram got it (no links)."""
    items = []
    for chunk in re.split(r"(?m)^▸\s*", text)[1:]:
        lines = [l.strip() for l in chunk.strip().splitlines() if l.strip()]
        if lines:
            items.append({"title": lines[0], "summary": " ".join(lines[1:]), "url": ""})
    return items


def main():
    files = sorted(glob.glob(os.path.join(LAST_SENT, "[0-9][0-9]-*.txt")))
    if not files:
        return
    digest = hashlib.sha256(b"".join(open(f, "rb").read() for f in files)).hexdigest()
    state = load("archive.json", {})
    sent = datetime.datetime.fromtimestamp(max(os.path.getmtime(f) for f in files), datetime.timezone.utc)
    day = sent.date().isoformat()
    os.makedirs(DAYS, exist_ok=True)
    path = os.path.join(DAYS, f"{day}.json")

    if state.get("digest") != digest:
        parts = {}
        for f in files:
            key = PARTS.get(os.path.basename(f)[:-4])
            if key:
                parts[key] = body(open(f, encoding="utf-8").read())
        doc = {"day": day, "sent_at": sent.strftime("%Y-%m-%d %H:%M UTC"),
               "briefing": parts.get("briefing", ""),
               "news": news_from_github(day) or news_from_telegram(parts.get("news", "")),
               "posts": [parts[k] for k in ("post1", "post2", "post3") if parts.get(k)],
               "article": parts.get("article", ""), "ideas": parts.get("ideas", "")}
        doc["links"] = any(n["url"] for n in doc["news"])
        with open(path + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(doc, fh, ensure_ascii=False)
        os.replace(path + ".tmp", path)
        state = {"digest": digest, "day": day, "notified": False, "links": doc["links"]}
        save("archive.json", state)
        print(f"saved {day}: {len(doc['news'])} stories, links: {doc['links']}")

    # The agent saves news/<day>.md to GitHub before it sends, but GitHub can be
    # a little behind: pick the links up on a later pass if they were missing.
    if not state.get("links"):
        news = news_from_github(day)
        if news and os.path.exists(path):
            doc = json.load(open(path, encoding="utf-8"))
            doc["news"], doc["links"] = news, True
            with open(path + ".tmp", "w", encoding="utf-8") as fh:
                json.dump(doc, fh, ensure_ascii=False)
            os.replace(path + ".tmp", path)
            state["links"] = True
            save("archive.json", state)
            print(f"{day}: links added from GitHub")

    # Everything the agent collected before it wrote, for the Data page.
    if not state.get("data"):
        import rawdata
        n = rawdata.fetch(day)
        if n:
            state["data"] = True
            save("archive.json", state)
            print(f"{day}: {n} collected items kept")

    if not state.get("notified"):
        import push
        doc = json.load(open(path, encoding="utf-8"))
        first = doc["news"][0]["title"] if doc["news"] else "Your brief is ready."
        n = push.send_all({"title": "Good morning, Chris", "body": first, "url": f"/#{day}"})
        state["notified"] = True
        save("archive.json", state)
        print(f"{day}: notified {n} device(s)")

    # One email per brief, only while it is fresh: turning email on later in
    # the day must not send an old brief. A failure is tried again next pass.
    age = (datetime.datetime.now(datetime.timezone.utc) - sent).total_seconds()
    if not state.get("mailed") and age < 3 * 3600 and state.get("mail_tries", 0) < 5:
        import mailer
        try:
            to = mailer.send_day(day)
        except Exception as e:
            state["mail_tries"] = state.get("mail_tries", 0) + 1
            print(f"{day}: email failed, try {state['mail_tries']} of 5: {type(e).__name__}: {str(e)[:160]}", file=sys.stderr)
        else:
            if to:
                state["mailed"] = True
                print(f"{day}: email sent")
        save("archive.json", state)


if __name__ == "__main__":
    main()
