# Linux Deploy For banner.ragva.org

These are deployment configuration templates for a future Linux package. This migration has not assembled or verified a deployment archive. The current local application is built from the repository root with `python scripts/build_studio.py`; its output is `dist/`. Future packaging must stage that output as `site/` and stage the current `backend/` alongside these templates according to the project release rules.

## Contents

- `site/` contains the frontend production build.
- `backend/` contains the FastAPI backend source.
- `nginx/banner.ragva.org.conf` is the virtual host config for `banner.ragva.org`.
- `systemd/` contains ready-to-install service units.
- `serve_frontend.py` serves the static frontend with SPA fallback on port `8810`.
- `install_banner_studio.sh` installs frontend, backend, systemd services, and nginx in one run.

## Recommended Target Layout

- Frontend service: `127.0.0.1:8810`
- Backend API service: `127.0.0.1:8811`
- Deployment folder: `/var/www/banner`
- `/etc/nginx/sites-available/banner.ragva.org.conf`

## Fast Install

If the archive is already unpacked, run:

```bash
cd /var/www/banner
sudo bash install_banner_studio.sh
```

After that, make sure `backend/.env` contains the VA_API_CORE_URL and the dedicated VA_API_CORE_KEY matching Core SERVICE_KEY_BANNER_STUDIO and restart the backend service if needed.

## Manual Install

1. Point the `banner.ragva.org` DNS record to the server IP.
2. Install Nginx and Python.

```bash
sudo apt update
sudo apt install -y nginx python3 python3-venv
```

3. Upload the archive to the server and unpack it.

```bash
sudo mkdir -p /var/www/banner
sudo unzip -o banner.ragva.org-single.zip -d /var/www/banner
sudo chown -R banner:banner /var/www/banner
```

4. Create the backend virtual environment and install dependencies:

```bash
cd /var/www/banner/backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

5. Create `backend/.env` with `VA_API_CORE_URL` and the dedicated `VA_API_CORE_KEY` matching Core's `SERVICE_KEY_BANNER_STUDIO`. vAMSYS credentials remain in Core.

6. Install the systemd services:

```bash
sudo cp /var/www/banner/systemd/banner-studio-backend.service /etc/systemd/system/banner-studio-backend.service
sudo cp /var/www/banner/systemd/banner-studio-frontend.service /etc/systemd/system/banner-studio-frontend.service
sudo systemctl daemon-reload
sudo systemctl enable --now banner-studio-backend.service
sudo systemctl enable --now banner-studio-frontend.service
```

7. Install the Nginx site config.

```bash
sudo cp /var/www/banner/nginx/banner.ragva.org.conf /etc/nginx/sites-available/banner.ragva.org.conf
sudo ln -sf /etc/nginx/sites-available/banner.ragva.org.conf /etc/nginx/sites-enabled/banner.ragva.org.conf
sudo nginx -t
sudo systemctl reload nginx
```

8. If `ufw` is enabled, open web traffic.

```bash
sudo ufw allow 'Nginx Full'
```

9. Issue and install the TLS certificate.

```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d banner.ragva.org
```

## Updating

Replace the files in `/var/www/banner` with a newer archive and reload Nginx.

```bash
sudo unzip -o banner.ragva.org-single.zip -d /var/www/banner
sudo chown -R banner:banner /var/www/banner
cd /var/www/banner/backend
.venv/bin/pip install -r requirements.txt
sudo systemctl restart banner-studio-backend.service
sudo systemctl restart banner-studio-frontend.service
sudo nginx -t
sudo systemctl reload nginx
```

## Health Check

After deployment, `http://banner.ragva.org/healthz` should return `ok`.

Useful checks:

```bash
sudo systemctl status banner-studio-backend.service --no-pager
sudo systemctl status banner-studio-frontend.service --no-pager
sudo ss -ltnp | grep -E ':8810|:8811'
curl -I http://127.0.0.1:8810
curl -I http://127.0.0.1:8811/api/health
```
