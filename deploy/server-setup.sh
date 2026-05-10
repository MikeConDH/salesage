#!/bin/bash
# Salesage — Vultr server setup script.
# Run on the Vultr box AFTER rsync of the project to /root/salesage/.
# Idempotent: re-running picks up code changes and restarts services.

set -euo pipefail

PROJECT_DIR=/root/salesage
API_DIR=$PROJECT_DIR/api
WEB_DIR=$PROJECT_DIR/web
PUBLIC_IP="${PUBLIC_IP:?set PUBLIC_IP=<your-vultr-ip> before running}"

cd "$PROJECT_DIR"

echo
echo "=== [1/7] Installing system dependencies ==="
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq curl ca-certificates build-essential python3.12 python3.12-venv git

echo
echo "=== [2/7] Installing Node.js 22 LTS ==="
if ! command -v node >/dev/null 2>&1 || [[ "$(node -v)" != v22.* ]]; then
  curl -fsSL https://deb.nodesource.com/setup_22.x | bash -
  apt-get install -y -qq nodejs
fi
echo "  node $(node -v) / npm $(npm -v)"

echo
echo "=== [3/7] Installing uv ==="
if [[ ! -x /root/.local/bin/uv ]]; then
  curl -LsSf https://astral.sh/uv/install.sh | sh
fi
export PATH="/root/.local/bin:$PATH"
echo "  uv $(uv --version)"

echo
echo "=== [4/7] Building API venv (uv sync) ==="
cd "$API_DIR"
uv sync

echo
echo "=== [5/7] Building Next.js production bundle ==="
cd "$WEB_DIR"
export NEXT_PUBLIC_API_BASE="http://${PUBLIC_IP}:8000"
echo "  NEXT_PUBLIC_API_BASE=$NEXT_PUBLIC_API_BASE"
npm install --silent
npm run build

echo
echo "=== [6/7] Installing systemd units ==="
cat > /etc/systemd/system/salesage-api.service <<EOF
[Unit]
Description=Salesage FastAPI
After=network.target

[Service]
Type=simple
WorkingDirectory=$API_DIR
ExecStart=/root/.local/bin/uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
Restart=always
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

cat > /etc/systemd/system/salesage-web.service <<EOF
[Unit]
Description=Salesage Next.js
After=network.target salesage-api.service

[Service]
Type=simple
WorkingDirectory=$WEB_DIR
Environment=NODE_ENV=production
Environment=PORT=3000
Environment=HOSTNAME=0.0.0.0
ExecStart=/usr/bin/npx next start -H 0.0.0.0 -p 3000
Restart=always
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now salesage-api salesage-web
sleep 3
systemctl restart salesage-api salesage-web

echo
echo "=== [7/7] Pre-warming caches ==="
# Wait for API to come up
for i in 1 2 3 4 5 6 7 8 9 10; do
  if curl -sS -o /dev/null http://localhost:8000/health; then break; fi
  sleep 1
done
# Trigger one full claw run to populate caches if not already pushed via rsync
curl -sS -X POST --max-time 90 \
  http://localhost:8000/api/customers/steelcrest-hamtramck/run-post-meeting \
  > /dev/null && echo "  cache warmed (or already populated)"

echo
echo "==========================================================================="
echo "  Salesage is live:"
echo
echo "    Inbox  http://${PUBLIC_IP}:3000"
echo "    API    http://${PUBLIC_IP}:8000  (try /health, /api/inbox)"
echo
echo "  Logs:"
echo "    journalctl -u salesage-api -f"
echo "    journalctl -u salesage-web -f"
echo
echo "  Restart:"
echo "    systemctl restart salesage-api salesage-web"
echo "==========================================================================="
