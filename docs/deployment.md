# FocusStudyAgent Deployment Guide (Docker & Cloud)

## Why Docker Plays an Essential Role

FocusStudyAgent runs two separate language runtimes plus static frontend assets and persistent database storage:

1. **`backend` Container (`python_backend/Dockerfile`):** Python 3.12-slim running FastAPI, SQLAlchemy ORM, APScheduler, and the LookML BI project (`/app/looker`). Port `8000` stays **private inside the Docker bridge network (`focus_net`)**.
2. **`gateway` Container (`node_server/Dockerfile`):** Node.js 22-alpine running Express Reverse Proxy, Helmet CSP, and rate limiting while serving the pure HTML/JS/CSS frontend (`/app/frontend`). Only port `3000` is published.
3. **Named Persistent Volume (`focus_data`):** Mounts to `/app/data/focus_study_agent.db` so user accounts, paired phones, usage telemetry, and agent rules survive container rebuilds and restarts.

Using Docker guarantees identical behavior on your laptop, staging server, or any cloud provider without manually installing Python virtualenvs or matching Node.js versions on the host OS.

---

## Step 1: Prepare Environment Variables

On your target server (or locally):

```bash
cp .env.example .env
```

Edit `.env` and set a strong production `SECRET_KEY` (at least 32 random bytes):

```env
NODE_ENV=production
PYTHON_ENV=production
SECRET_KEY=<generate_with_openssl_rand_hex_48>
CORS_ORIGIN=https://focus.yourdomain.com
FORCE_HTTPS=true
RATE_LIMIT_MAX_REQUESTS=300
DEFAULT_TIMEZONE=Asia/Kolkata
```

*(If testing over plain `http://<SERVER_IP>:3000` before adding a domain/HTTPS, keep `FORCE_HTTPS=false`.)*

---

## Step 2: Deploy with Docker Compose

Run from the `FocusStudyAgent/` repository root:

```bash
docker compose up -d --build
```

Verify both containers are healthy:

```bash
docker compose ps
curl http://127.0.0.1:3000/api/health
```

Expected response:
```json
{
  "status": "UP",
  "backend": { "status": "HEALTHY", "database": { "engine": "SQLite" } }
}
```

---

## Step 3: Enable Public HTTPS (Required for Reliable Mobile Access Everywhere)

Android phones work on both Wi-Fi and 4G/5G mobile data when your gateway is served behind HTTPS:

1. Point an `A` DNS record (e.g., `focus.yourdomain.com`) to your cloud server's public IPv4 address.
2. Open ports `80` and `443` in your cloud security group / firewall (keep `8000` closed, and close `3000` once Caddy is proxying locally).
3. Install **Caddy** on Ubuntu/Debian:
   ```bash
   sudo apt update && sudo apt install -y caddy
   ```
4. Update `deploy/Caddyfile` with your domain and apply it:
   ```bash
   sudo cp deploy/Caddyfile /etc/caddy/Caddyfile
   sudo systemctl reload caddy
   ```
Caddy automatically issues and renews **Let's Encrypt TLS certificates** and proxies `https://focus.yourdomain.com` cleanly to `127.0.0.1:3000`.

---

## Step 4: Connect Your Android Companion App

1. Open the **FocusStudyAgent** mobile app.
2. Under **Pair with Web Dashboard → Backend URL**, enter:
   `https://focus.yourdomain.com/api`
3. In your browser at `https://focus.yourdomain.com`, log in → **Settings → Pair New Device → Generate New Pairing Code**.
4. Enter the 6-digit code in the mobile app and tap **Authorize & Pair**.

---

## Common Operational Commands

- **View live logs:** `docker compose logs -f gateway backend`
- **Restart after updates:** `docker compose up -d --build`
- **Stop containers (keeps database intact):** `docker compose down`
- **Back up SQLite database:**
  ```bash
  docker cp focus_study_backend:/app/data/focus_study_agent.db ./backup_focus.db
  ```
