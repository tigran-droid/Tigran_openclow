"""Server only. Turn on the morning email to Chris.

Asks for the sending Gmail address, its Google App Password (typed hidden) and
Chris's address. A test goes to the SENDER first; only if that works is
anything saved. Chris gets his first email with the next brief.
Usage:  /opt/aotw-app/venv/bin/python /opt/aotw-app/set_email.py [off]"""
import datetime, getpass, os, re, smtplib, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import STATE, save  # noqa: E402
import mailer  # noqa: E402

if sys.argv[1:] == ["off"]:
    if os.path.exists(os.path.join(STATE, "mail.json")):
        os.remove(os.path.join(STATE, "mail.json"))
    sys.exit("Email is off.")


def ask(label):
    value = input(label).strip()
    if not re.fullmatch(r"[^@\s<>\"]+@[^@\s<>\"]+\.[A-Za-z]{2,}", value):
        sys.exit("That is not an email address. Nothing saved.")
    return value


user = ask("1/3  Send FROM this Gmail address: ")
password = re.sub(r"[^A-Za-z]", "", getpass.getpass("2/3  Its Google App Password, 16 letters (nothing is shown): "))
if len(password) != 16:
    sys.exit(f"Received {len(password)} letters, an App Password has 16. Nothing saved.")
to = ask("3/3  Send TO Chris at this address: ")

print(f"Sending a test to {user} ...")
try:
    mailer.send(mailer.build(datetime.date.today().isoformat(), user, user), user, password)
except (smtplib.SMTPException, OSError) as e:
    sys.exit(f"The test failed: {type(e).__name__}: {str(e)[:200]}\nNothing saved.")
save("mail.json", {"user": user, "password": password, "to": to})
print(f"DONE. Look at the test in {user}. Chris ({to}) gets his first email with the next brief.")
