#!/bin/bash
# Add nginx as a reverse proxy on port 80, fronting both the API (8000)
# and the Next.js app (3000). Run AFTER server-setup.sh has succeeded.

set -euo pipefail

PROJECT_DIR=/root/salesage
WEB_DIR=$PROJECT_DIR/web
PUBLIC_IP="${PUBLIC_IP:?set PUBLIC_IP=<your-vultr-ip> before running}"

echo "=== [1/4] Installing nginx ==="
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq nginx

echo
echo "=== [2/4] Writing /etc/nginx/sites-available/salesage ==="
cat > /etc/nginx/sites-available/salesage <<'NGINX_EOF'
server {
    listen 80 default_server;
    listen [::]:80 default_server;
    server_name _;

    # FastAPI: /api, /health, /openapi.json
    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        # SSE: no buffering, long timeouts so claw events stream cleanly
        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 300s;
        proxy_send_timeout 300s;
        chunked_transfer_encoding off;
    }
    location = /health        { proxy_pass http://127.0.0.1:8000; }
    location = /openapi.json  { proxy_pass http://127.0.0.1:8000; }

    # Everything else: Next.js
    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
NGINX_EOF

# Disable default site, enable ours
rm -f /etc/nginx/sites-enabled/default
ln -sf /etc/nginx/sites-available/salesage /etc/nginx/sites-enabled/salesage
nginx -t

echo
echo "=== [3/4] Rebuilding Next.js with same-origin API base ==="
# Browser fetches http://<ip>/api/... → nginx routes to FastAPI on :8000.
# Same origin = no CORS hop, no port-block risk.
cd "$WEB_DIR"
export NEXT_PUBLIC_API_BASE="http://${PUBLIC_IP}"
echo "  NEXT_PUBLIC_API_BASE=$NEXT_PUBLIC_API_BASE"
npm run build

echo
echo "=== [4/4] Restarting services ==="
systemctl restart salesage-web
systemctl reload nginx || systemctl restart nginx
sleep 2

echo
echo "==========================================================="
echo "  Salesage live on standard port 80:"
echo
echo "    http://${PUBLIC_IP}"
echo
echo "  /api/* and /health route through nginx to FastAPI :8000"
echo "  /        routes through nginx to Next.js :3000"
echo "==========================================================="
