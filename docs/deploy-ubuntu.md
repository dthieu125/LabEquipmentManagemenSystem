# Deploying on Ubuntu (production)

Step-by-step guide to run the Lab Equipment Management System on an Ubuntu server with
Docker Compose, an Nginx reverse proxy, HTTPS via Let's Encrypt, automatic start on
reboot, and routine backups.

Targets: Ubuntu 22.04 LTS / 24.04 LTS, Docker Engine 24+ with the Compose plugin.

## 1. Install Docker and Compose

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg git

# Docker official repository
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
sudo usermod -aG docker "$USER"
```

Log out and back in so the `docker` group takes effect. Verify:

```bash
docker --version && docker compose version
```

## 2. Clone the repository

```bash
sudo mkdir -p /opt/lab-equipment
sudo chown "$USER":docker /opt/lab-equipment
cd /opt/lab-equipment
git clone <your-repository-url> .
```

## 3. Configure the environment

```bash
cp .env.example .env
nano .env
```

Production values you must change:

| Variable | Production value |
| --- | --- |
| `POSTGRES_PASSWORD` | A long random password (`openssl rand -hex 24`) |
| `DJANGO_SECRET_KEY` | `openssl rand -hex 32` |
| `DJANGO_DEBUG` | `false` |
| `DJANGO_ALLOWED_HOSTS` | `lab.example.com` (your public domain) |
| `DJANGO_CORS_ALLOWED_ORIGINS` | `https://lab.example.com` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://lab.example.com` |
| `VITE_API_BASE_URL` | `https://lab.example.com/api/v1` |
| `VITE_WS_BASE_URL` | `wss://lab.example.com/ws` |
| `DEMO_ADMIN_EMAIL` / `DEMO_ADMIN_PASSWORD` | Your real admin credentials |
| `SELF_REGISTRATION_ENABLED` | `false` unless you want public registration |

Set `APP_VERSION` to the commit SHA or a release tag for the release-version polling feature.

## 4. Build and start the production stack

```bash
# Build images (only needed the first time, or when the code/Dockerfiles change)
docker compose -f docker-compose.prod.yml up -d --build

# Later starts reuse the built images - no --build required:
docker compose -f docker-compose.prod.yml up -d
```

What runs:

- `backend` — Django ASGI (uvicorn) on the internal network, runs migrations + seeds demo
  admin and demo data on every start (idempotent)
- `worker` / `beat` — Celery worker and scheduler for imports, exports, and reminders
- `db` (PostgreSQL) and `redis` — persistent data in named volumes
- `frontend` — built React app served by Nginx on host port **8080**

Check status and logs:

```bash
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml logs -f backend
```

If this is the first run, `seed_demo_data` creates the demo categories, locations, and
custom fields used by the CSV/Excel import samples in `docs/sample-data/`.

## 5. Start automatically on reboot

Every service declares `restart: unless-stopped`, so Docker restarts the stack whenever
the daemon starts. If you prefer systemd instead:

```bash
sudo tee /etc/systemd/system/lab-equipment.service > /dev/null <<'EOF'
[Unit]
Description=Lab Equipment Management (Docker Compose)
Requires=docker.service
After=docker.service network-online.target

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory=/opt/lab-equipment
ExecStart=/usr/bin/docker compose -f docker-compose.prod.yml up -d
ExecStop=/usr/bin/docker compose -f docker-compose.prod.yml down
TimeoutStartSec=300

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now lab-equipment.service
```

## 6. Nginx reverse proxy with HTTPS

The frontend is already Nginx itself, but it listens on port 8080. Expose it on 443 with
a host-level reverse proxy. Example `/etc/nginx/sites-available/lab-equipment`:

```nginx
server {
    listen 80;
    server_name lab.example.com;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl http2;
    server_name lab.example.com;

    ssl_certificate     /etc/letsencrypt/live/lab.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/lab.example.com/privkey.pem;

    client_max_body_size 20m;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto https;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/lab-equipment /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
```

Obtain the certificate (first time):

```bash
sudo apt-get install -y certbot python3-certbot-nginx
sudo certbot --nginx -d lab.example.com
```

`certbot` renews automatically via a systemd timer; renewals reload nginx.

Notes:

- The Django `production` settings already require HTTPS (`SECURE_SSL_REDIRECT`,
  HSTS, secure cookies), so traffic is forced to https by the app itself.
- WebSockets (`/ws/...`) are proxied transparently by the same `location /` block.
- The backend port 8000 is never exposed to the host; only the frontend (8080) is.

## 7. Backups

The only state is the `postgres_data` database volume and the `media_data` volume
(uploaded import files, error reports, export files). Backup both:

```bash
cd /opt/lab-equipment
mkdir -p backups

# Database dump
docker compose -f docker-compose.prod.yml exec -T db pg_dump -U lab_equipment -d lab_equipment \
  | gzip > "backups/db-$(date +%F-%H%M).sql.gz"

# Uploaded/exported files (keeps timestamps and ownership)
docker run --rm -v lab_equipment_manager_media_data:/data -v "$PWD/backups":/backup \
  alpine sh -c "cd /data && tar czf /backup/media-$(date +%F-%H%M).tar.gz ."
```

Restore:

```bash
gunzip -c backups/db-YYYY-MM-DD-HHMM.sql.gz | docker compose -f docker-compose.prod.yml exec -T db psql -U lab_equipment -d lab_equipment
docker run --rm -v lab_equipment_manager_media_data:/data -v "$PWD/backups":/backup \
  alpine sh -c "rm -rf /data/* && tar xzf /backup/media-YYYY-MM-DD-HHMM.tar.gz -C /data"
```

Volume names follow the Compose project name; list them with `docker volume ls | grep lab_equipment_manager`.

## 8. Updating the application

```bash
cd /opt/lab-equipment
git pull
docker compose -f docker-compose.prod.yml up -d --build   # rebuild because the code changed
docker compose -f docker-compose.prod.yml ps
```

Migrations run automatically when the backend container starts. To redeploy after a
failed release, `git checkout <previous-tag>` and repeat the build/start steps, or call
the rollback webhook if `DEPLOYMENT_ROLLBACK_WEBHOOK_URL` is configured.

## 9. Verification checklist

```bash
# Containers all running
docker compose -f docker-compose.prod.yml ps

# Health endpoint
curl -s http://127.0.0.1:8080/api/v1/health/    # via nginx? use https://lab.example.com/api/v1/health/

# Logs clean (no ERROR spam)
docker compose -f docker-compose.prod.yml logs --tail=100 backend

# HTTPS works and redirects correctly
curl -sI https://lab.example.com | head -n 5
```

Open `https://lab.example.com`, log in with the admin credentials from `.env`, and test a
CSV import with the sample files in `docs/sample-data/`.

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| `ImproperlyConfigured: DJANGO_SECRET_KEY must be set` | Set a real secret in `.env` and restart the backend. |
| 400 `DisallowedHost` | Add the domain to `DJANGO_ALLOWED_HOSTS`. |
| Port 5432 already in use | The dev compose file maps Postgres to the host; the production file does not. Run only one stack, or change ports. |
| Upload fails with 413 | Raise `client_max_body_size` in nginx (uploads are capped at 10 MB by the app). |
| 502 Bad Gateway | `docker compose -f docker-compose.prod.yml ps` — one service is restarting; check `logs backend`. |
| Realtime updates stuck | Confirm the browser uses `wss://` and nginx proxies `/ws/` (covered by the `location /` block). |
