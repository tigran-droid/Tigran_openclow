#!/bin/sh
# Install or update Chris's news app on the AotW server. Run as root from the
# folder this script was copied with (it holds the app's files). Safe to rerun.
set -e
SRC="$(cd "$(dirname "$0")/.." && pwd)"

command -v caddy >/dev/null || DEBIAN_FRONTEND=noninteractive apt-get install -y caddy >/dev/null

mkdir -p /opt/aotw-app /var/lib/aotw-app/days
chmod 700 /var/lib/aotw-app
cp "$SRC"/*.py /opt/aotw-app/
rm -rf /opt/aotw-app/static && cp -r "$SRC/static" /opt/aotw-app/static
[ -x /opt/aotw-app/venv/bin/python ] || python3 -m venv --system-site-packages /opt/aotw-app/venv
/opt/aotw-app/venv/bin/pip install -q --disable-pip-version-check pywebpush==2.0.3

cp "$SRC/deploy/aotw-app.service" "$SRC/deploy/aotw-archive.service" "$SRC/deploy/aotw-archive.timer" "$SRC/deploy/aotw-sources.service" "$SRC/deploy/aotw-sources.timer" /etc/systemd/system/
cp "$SRC/deploy/Caddyfile" /etc/caddy/Caddyfile
ufw allow 80/tcp >/dev/null
ufw allow 443/tcp >/dev/null

systemctl daemon-reload
systemctl enable --now aotw-app.service aotw-archive.timer aotw-sources.timer >/dev/null 2>&1
systemctl restart aotw-app.service
systemctl reload caddy || systemctl restart caddy
echo "installed"
