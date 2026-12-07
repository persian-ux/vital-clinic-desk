# Vital ClinicDesk + CareBot — Next.js edition

The frontend now runs in **Next.js 16.4.2 / React 19.3.1**. Django 5.2.17 and the existing MySQL data models, scheduling rules, billing ledger, recall workflow, CareBot logic and notification worker remain in place. The original visual styling is retained.

For the reported Windows setup error, use **WINDOWS_SETUP_FIX.md**. The installer now checks extraction first and runs Node tools without the Windows npm command shim.

## Start here on Windows

1. Extract the whole ZIP into a normal local folder, for example `D:\Vital-ClinicDesk`. Do not run it inside the ZIP.
2. Install **Node.js 22 or newer**, **Python 3.12–3.14**, and **MySQL**. Use a currently patched MySQL release; the integration tests used MySQL 8.0.46. MySQL 8.4 is the container deployment target.
3. Create the dedicated database and database user using `docs/MYSQL_SETUP.md`.
4. Run `setup_local.cmd`. It installs Python and Node dependencies, creates your private environment settings, applies existing migrations, and offers to create an owner and optional fictional demo data.
5. Run `start_local.cmd` and open **http://localhost:3000**. Keep the terminal open.
6. Sign in. MFA is enabled by default in newly generated local/production settings: scan the account-security QR code with an authenticator, confirm with your password and code, and save the eight recovery codes.

Full instructions: **QUICKSTART_WINDOWS.md**. A clean setup contains no pre-shared passwords. Optional demo credentials are generated locally in `.demo_credentials.txt`.

## What runs

| Component | Local address | Responsibility |
|---|---|---|
| Next.js | `http://localhost:3000` | React screens and same-origin API gateway |
| Django | `http://127.0.0.1:8000` | Authentication, permissions, form validation, business services, downloads |
| MySQL | Your configured DB host/port | Existing schema and transaction locks |
| Notification worker | Background process | Existing consent-aware reminder delivery |

Visit port 3000 for the migrated product. Port 8000 is a private backend; its legacy HTML rendering remains for regression compatibility and diagnosis. Next.js renders real React components from explicit JSON contracts; it does not embed Django-rendered HTML, use an iframe, or use `dangerouslySetInnerHTML`.

CSS remains CSS inside the Next.js project. Replacing the rendering framework does not require changing the established design system.

## Project layout

- `frontend/app/`, `frontend/components/`: Next.js App Router, React screens, forms and interaction handlers.
- `frontend/app/api/clinic/`: bounded, same-origin gateway to Django; cookies and CSRF remain server-controlled.
- `clinic/presentation.py`: versioned, allow-listed JSON data and form schemas, after existing permission checks.
- `clinic/`: existing Django application plus targeted security fixes.
- `tests/test_workflows.py`: original functional/security/concurrency tests.
- `tests/test_next_security.py`: migration and additional security regressions.
- `frontend/tests/`: browser workflows and navigation tests.
- `deploy/`, `compose.yaml`: production configuration for a private backend, Node server, MySQL, worker and TLS reverse proxy.

## Existing installations

Back up your database, private attachments and encryption key first. Use a separate checkout of this release, copy your existing private `.env`, and keep the same database and `ENCRYPTION_KEY`. No schema changes were needed for this migration. Run `manage.py migrate --check` and the supplied tests against a separate test database before switching traffic.

Update `PUBLIC_BASE_URL` and `CSRF_TRUSTED_ORIGINS` to the Next.js origin. Set `frontend/.env.local` from `frontend/.env.example`. Preserve existing credentials; never run demo seeding against a real clinic merely to obtain a login.

## Verification and deployment

See **TEST_REPORT.md**, **docs/SECURITY_REVIEW.md**, **docs/MIGRATION_NOTES.md** and **docs/DEPLOYMENT.md**. Use `npm ci`, not an unreviewed dependency upgrade, to reproduce the tested Next.js version.

The package is prepared for local testing and deployment on infrastructure that supports Node, Python, MySQL, persistent private storage and a background worker. A domain name is configurable. Static-only hosting cannot run the complete application. No live hosting account, DNS, production integration or TLS certificate has been provisioned by this work.
