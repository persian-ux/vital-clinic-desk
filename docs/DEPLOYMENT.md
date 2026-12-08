# Deploying the Next.js edition

This release needs a Node server, a Python server, MySQL, persistent private attachment storage and a continuously running notification worker. Use a VPS, containers, or a hosting platform that provides all of these. A static website hosting plan alone is insufficient. The public domain is configurable; no domain is hard-coded into application logic.

The production build and local browser workflows were exercised. Docker images, systemd units, your DNS/TLS and a real hosting provider were not executed in this review. Validate the selected deployment in staging before admitting real records.

## Vercel frontend-only deployment

Vercel can host the Next.js frontend, but this is not a complete clinic deployment. Django, MySQL, persistent private attachment storage and the notification worker must run on separate infrastructure. Until Django is deployed, the frontend can build and render, but clinic API requests will fail with a server-unavailable response.

1. Import the repository into Vercel and set **Root Directory** to `frontend`. Use the detected Next.js framework settings and Node.js 22 or newer.
2. After choosing the production domain, add the following server-side environment variable in the Vercel project settings for **Production**:

   | Variable | Value |
   |---|---|
   | `APP_ORIGIN` | The exact public origin, e.g. `https://clinic.example.com` (no path) |

   Redeploy after changing environment variables. Do not add a dummy or localhost `BACKEND_ORIGIN`; it must be set to the HTTPS origin of a deployed Django service before clinic API requests can work.
3. When Django is available, set `BACKEND_ORIGIN` in Vercel to its reachable origin, then configure Django `PUBLIC_BASE_URL`, `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` for the same public frontend origin. Keep the database, private files and worker on infrastructure designed for persistent state.

This repository is not linked to a Vercel project, so its environment variables must be entered in Vercel's project settings. Do not expose server variables with a `NEXT_PUBLIC_` prefix.

## Keep the public origin consistent

For a domain such as `clinic.example.com`, use:

| Setting | Value |
|---|---|
| Django `PUBLIC_BASE_URL` | `https://clinic.example.com` |
| Django `ALLOWED_HOSTS` | `clinic.example.com` |
| Django `CSRF_TRUSTED_ORIGINS` | `https://clinic.example.com` |
| Next `APP_ORIGIN` | `https://clinic.example.com` |
| Next `BACKEND_ORIGIN` | Private Django address, e.g. `http://127.0.0.1:8000` |

Use the exact origin, without a path. Choose one canonical hostname and redirect alternate hostnames to it. A domain change requires updating these values and restarting the services; it does not require rewriting application code. Previously issued private links contain the previous public origin, so provide a controlled redirect while they expire.

Production backend settings must use `DEBUG=False`, unique `SECRET_KEY` and `ENCRYPTION_KEY`, `MFA_REQUIRED=True` and `MFA_REQUIRED_ALL=True`. Keep the existing encryption key when upgrading an existing installation. Never include real keys or passwords in the ZIP, repository, image, public directory or browser variables.

## Option A: Docker Compose on a VPS

The supplied `compose.yaml` uses Caddy for HTTPS, Next.js, Django/Gunicorn, a notification worker and MySQL 8.4. Only ports 80/443 are published. Database and attachment data use persistent volumes. The backend trusts only the frontend container's configured address for client-IP rate limits.

1. Install Docker Engine and Compose on the chosen server. Point the domain's DNS to it and allow inbound 80/443. Ensure the private subnet `172.30.23.0/24` does not conflict with existing networks; if changed, update the frontend address and backend `TRUSTED_PROXY_IPS` together.
2. Extract the source and create private settings:

   ```sh
   cp deploy/compose.env.example deploy/compose.env
   cp .env.production.example deploy/backend.env
   chmod 600 deploy/compose.env deploy/backend.env
   ```

   Edit `deploy/compose.env`: set `DOMAIN`, a unique app database password and a different root database password. Edit `deploy/backend.env`: set the public-origin values above, keys and your integrations. Compose supplies the DB connection values and trusted proxy address to the backend. Generate keys on the server using a Python environment with the supplied requirements:

   ```sh
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
   ```

3. Build and initialise a new installation. For an upgrade, take a verified backup first and retain the existing data volumes and encryption key.

   ```sh
   docker compose --env-file deploy/compose.env build
   docker compose --env-file deploy/compose.env up -d db
   docker compose --env-file deploy/compose.env run --rm backend python manage.py migrate --noinput
   docker compose --env-file deploy/compose.env run --rm backend python manage.py check --deploy
   docker compose --env-file deploy/compose.env run --rm backend python manage.py create_clinic_owner
   docker compose --env-file deploy/compose.env up -d
   ```

   Create an owner only when needed; never run demo seeding on a real clinic to obtain access. Caddy obtains and renews certificates when DNS and port access are correct.
4. Visit the HTTPS domain, enrol MFA, configure the clinic and perform the acceptance checks below. Check `docker compose --env-file deploy/compose.env ps` and service logs for errors without enabling request-body or private-link logging.

The Compose database user is scoped to the application database and initially has schema permissions for migrations. For a stricter production separation, create distinct migration and runtime identities using `docs/MYSQL_SETUP.md`, supply the runtime identity to backend/worker, and use the migration identity only for operator commands. Do not expose MySQL, port 8000, or port 3000 to the internet. Do not run `docker compose down -v` on a live installation: it deletes persistent volumes.

The application backup command requires MySQL client tools, which are not installed in the minimal runtime image. For this topology, configure a separate backup job/container with matching client tools and access to the private media volume, or use a managed encrypted database backup plus private-volume snapshots. Coordinate writes, keep keys separately, and prove restoration before relying on a backup.

## Option B: Linux services and Nginx

Templates are provided for a conventional Linux host. Adapt paths and service users to your host; the templates assume `/srv/vital/Vital-ClinicDesk` and a dedicated `vital` account. Use the already installed supported Python (3.12–3.14), Node 22+ and a patched MySQL server. Do not replace the operating system's Python. Linux mysqlclient installation requires a compiler, pkg-config and MySQL-compatible development headers.

1. Create the database and scoped identities as in `docs/MYSQL_SETUP.md`. Install Python requirements into the project virtual environment:

   ```sh
   python3 -m venv .venv
   .venv/bin/python -m pip install -r requirements/production.txt
   cd frontend
   npm ci
   npm run build
   cd ..
   ```

2. Install private files `/etc/vital/vital.env` from `.env.production.example` and `/etc/vital/frontend.env` from `deploy/frontend.env.example`. Make them readable only by root and the service account. For this loopback topology use `TRUST_PROXY=True`, `TRUSTED_PROXY_IPS=127.0.0.1,::1` in Django and `TRUST_PROXY=true` in Next. The Nginx configuration overwrites the client-IP headers. Trust these headers only when direct access to Next and Django is blocked.
3. Run migrations using the migration identity in the protected backend environment, then switch back to the limited runtime identity:

   ```sh
   .venv/bin/python scripts/manage_production.py migrate --noinput
   .venv/bin/python scripts/manage_production.py check --deploy
   .venv/bin/python scripts/manage_production.py create_clinic_owner
   ```

4. Create `private_media` and `.run`, owned by `vital` with private permissions. The service account also needs write access to `frontend/.next` for standalone asset preparation. Install `deploy/vital-web.service`, `deploy/vital-next.service` and `deploy/vital-worker.service` into systemd. Enable and start all three after inspecting their paths and environment files.
5. Replace `clinic.example.com` and certificate paths in `deploy/nginx.conf`, obtain a valid certificate, run `nginx -t`, and enable the configuration. Only Nginx should be reachable publicly. It forwards every product route to Next.js on port 3000. Django stays on loopback port 8000. Attachments are served only through authenticated application routes.

The management wrapper deliberately requires `DEBUG=False` and loads the protected environment file. On an existing installation, preserve all secrets and records. No new schema migration is introduced by this frontend migration.

## Staging acceptance and operation

- Check the chosen hostname over HTTPS; HTTP must redirect to HTTPS. Verify secure cookies, CSP and origin/CSRF rejection through the actual proxy.
- Create separate staff accounts with the minimum roles and branch access. Enrol MFA; verify login, recovery and offboarding. Save recovery codes securely.
- Exercise booking and conflict validation, authorised patient records, encounters, invoices/payments/refunds, downloads, imports and public links using fictional records.
- Verify rate limits per client IP behind the selected ingress. Do not add another proxy without reviewing which addresses and headers are trusted. The supplied topology supports one trusted ingress; generic CDN forwarding headers are not implicitly trusted.
- Configure SMTP and test password reset. Optional AI and WhatsApp require your own credentials and provider setup. Confirm consent and delivery mode before enabling live messages. The preserved WhatsApp callback path is `/webhooks/whatsapp/`.
- Confirm the notification worker remains healthy after restarts, database/media persist, encrypted backups can be restored, time is synchronised for TOTP, and logs omit patient data and capability URLs.
- Keep dependency/OS updates on a planned patch-and-test process. Review local healthcare, privacy, retention and hosting requirements with the responsible operator; this technical review is not a certification.

No outbound provider delivery, DNS change or live deployment was performed as part of the supplied ZIP review.
