"""Server only. Set the app's password (typed hidden, never printed).
Only a salted PBKDF2 hash is stored. Existing logins are signed out.
Usage:  python3 /opt/aotw-app/set_password.py"""
import getpass, hashlib, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import save  # noqa: E402

first = getpass.getpass("New password for Chris's app (nothing is shown): ")
if len(first) < 8:
    sys.exit("Use at least 8 characters. Nothing saved.")
if getpass.getpass("Type it again: ") != first:
    sys.exit("The two did not match. Nothing saved.")
salt, n = os.urandom(16), 600_000
save("password.json", {"salt": salt.hex(), "iterations": n, "hash": hashlib.pbkdf2_hmac("sha256", first.encode(), salt, n).hex()})
save("sessions.json", {})
print("SAVED. Open the app and log in with it. You can close this tab.")
