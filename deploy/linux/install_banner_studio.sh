#!/usr/bin/env bash

set -euo pipefail

DEPLOY_ROOT="/var/www/banner"
NGINX_SITE="banner.ragva.org.conf"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ "${EUID}" -ne 0 ]]; then
  echo "Run this script with sudo."
  exit 1
fi

apt update
apt install -y nginx python3 python3-venv

mkdir -p "${DEPLOY_ROOT}"
id banner >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin banner

cp -R "${SCRIPT_DIR}/site" "${DEPLOY_ROOT}/site"
cp -R "${SCRIPT_DIR}/backend" "${DEPLOY_ROOT}/backend"
cp -R "${SCRIPT_DIR}/nginx" "${DEPLOY_ROOT}/nginx"
cp -R "${SCRIPT_DIR}/systemd" "${DEPLOY_ROOT}/systemd"
cp "${SCRIPT_DIR}/serve_frontend.py" "${DEPLOY_ROOT}/serve_frontend.py"
cp "${SCRIPT_DIR}/README.md" "${DEPLOY_ROOT}/README.md"

chown -R banner:banner "${DEPLOY_ROOT}"

cd "${DEPLOY_ROOT}/backend"
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt

cp "${DEPLOY_ROOT}/systemd/banner-studio-backend.service" /etc/systemd/system/banner-studio-backend.service
cp "${DEPLOY_ROOT}/systemd/banner-studio-frontend.service" /etc/systemd/system/banner-studio-frontend.service
systemctl daemon-reload
systemctl enable --now banner-studio-backend.service
systemctl enable --now banner-studio-frontend.service

cp "${DEPLOY_ROOT}/nginx/${NGINX_SITE}" "/etc/nginx/sites-available/${NGINX_SITE}"
ln -sf "/etc/nginx/sites-available/${NGINX_SITE}" "/etc/nginx/sites-enabled/${NGINX_SITE}"
nginx -t
systemctl reload nginx

echo
echo "Install complete."
echo "If backend/.env is missing or outdated, place it at ${DEPLOY_ROOT}/backend/.env and restart banner-studio-backend.service."
echo "Check services with: systemctl status banner-studio-backend.service --no-pager"
echo "Check services with: systemctl status banner-studio-frontend.service --no-pager"
echo "Backend health: curl -I http://127.0.0.1:8811/api/health"
