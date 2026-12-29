"""The morning email: "Good morning, Chris" and one button to that day's news.

Server only. Off until set_email.py has been run: it saves the sending Gmail
address, its App Password and Chris's address in the state folder, readable by
root alone. The email holds no news text; the news is read in the app.
"""
import datetime, os, smtplib, ssl, sys
from email.message import EmailMessage
from email.utils import formataddr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import SITE, load  # noqa: E402

SERIF, SANS = "'Instrument Serif',Georgia,'Times New Roman',serif", "Inter,'Helvetica Neue',Helvetica,Arial,sans-serif"


def build(day, user, to):
    d = datetime.date.fromisoformat(day)
    date, link = f"{d:%A} {d.day} {d:%B}", f"{SITE}/#{day}"
    msg = EmailMessage()
    msg["From"], msg["To"] = formataddr(("Ahead of the Wave News", user)), to
    msg["Subject"] = f"Good morning, Chris. Your AI news for {date}"
    msg.set_content(f"Good morning, Chris,\n\nhere is your news for {date}:\n{link}\n")
    msg.add_alternative(f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="color-scheme" content="dark"></head>
<body style="margin:0;padding:0;background:#000000">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" bgcolor="#000000" style="background:#000000"><tr><td align="center" style="padding:40px 20px 56px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:520px">
<tr><td style="padding-bottom:52px"><img src="{SITE}/logo.png" width="132" alt="Ahead of the Wave" style="display:block;border:0;color:#eceae4;font:bold 16px {SANS}"></td></tr>
<tr><td style="font:400 32px/1.1 {SERIF};color:#eceae4">Good morning,</td></tr>
<tr><td style="font:400 96px/0.95 {SERIF};letter-spacing:-3px;color:#eceae4">CHRIS</td></tr>
<tr><td align="right" style="font:400 32px/1.3 {SERIF};color:#eceae4;padding-bottom:40px">here is your news.</td></tr>
<tr><td style="border-top:1px solid #2a2a29;padding:26px 0 26px;font:400 16px/1.6 {SANS};color:#bdbbb6">{date}. The day's stories with their sources, and the posts and article written for you.</td></tr>
<tr><td><table role="presentation" cellpadding="0" cellspacing="0"><tr><td bgcolor="#ffffff" style="background:#ffffff;border-radius:99px">
<a href="{link}" style="display:inline-block;padding:15px 28px;font:bold 16px/1 {SANS};color:#000000;text-decoration:none">Open today&#8217;s news &#8594;</a></td></tr></table></td></tr>
</table></td></tr></table></body></html>""", subtype="html")
    return msg


def send(msg, user, password):
    with smtplib.SMTP("smtp.gmail.com", 587, timeout=60) as s:
        s.starttls(context=ssl.create_default_context())
        s.login(user, password)
        s.send_message(msg)


def send_day(day):
    """Send the day's email. None when email is not set up yet."""
    c = load("mail.json", None)
    if not c:
        return None
    send(build(day, c["user"], c["to"]), c["user"], c["password"])
    return c["to"]
