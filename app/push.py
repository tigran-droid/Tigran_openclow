"""Web push for Chris's news app (server only, runs in /opt/aotw-app/venv).

The VAPID key pair is made once and kept in the state folder: the private key
never leaves the server; the public key is what the page subscribes with.
"""
import base64, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import SITE, STATE, load, save  # noqa: E402

PRIVATE = os.path.join(STATE, "vapid_private.pem")


def public_key():
    from cryptography.hazmat.primitives import serialization
    from py_vapid import Vapid
    if not os.path.exists(PRIVATE):
        v = Vapid()
        v.generate_keys()
        v.save_key(PRIVATE)
        os.chmod(PRIVATE, 0o600)
    v = Vapid.from_file(PRIVATE)
    raw = v.public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def send_all(message):
    """Send one notification to every saved device. Returns how many got it.
    A device that the push service says is gone (404/410) is dropped."""
    from pywebpush import WebPushException, webpush
    public_key()
    subs, kept, ok = load("subscriptions.json", []), [], 0
    for sub in subs:
        try:
            webpush(subscription_info=sub, data=json.dumps(message), vapid_private_key=PRIVATE,
                    vapid_claims={"sub": SITE}, ttl=12 * 3600)
            ok += 1
            kept.append(sub)
        except WebPushException as e:
            code = getattr(e.response, "status_code", None)
            print(f"push failed ({code}): {str(e)[:120]}", file=sys.stderr)
            if code not in (404, 410):
                kept.append(sub)
    if len(kept) != len(subs):
        save("subscriptions.json", kept)
    return ok


if __name__ == "__main__":
    # python3 push.py test  -> a test notification to every device
    if sys.argv[1:] == ["test"]:
        print("sent to", send_all({"title": "AotW News", "body": "Notifications are on.", "url": "/"}), "device(s)")
    else:
        print(public_key())
