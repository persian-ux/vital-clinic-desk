# Windows localhost guide — Next.js edition

## 1. Extract and check tools

Extract the entire `Vital-ClinicDesk` folder to a local path, such as `D:\Vital-ClinicDesk`. Open PowerShell there. Do not run from Windows' ZIP preview.

```powershell
node --version
npm.cmd --version
py --version
```

Use Node 22+ and Python 3.12–3.14. If the Python launcher selects an unsupported version, select an installed interpreter explicitly, for example `py -3.12 scripts\bootstrap.py`.

Install/start MySQL and create a dedicated project database/user using `docs/MYSQL_SETUP.md`. The original MySQL backend is retained; there is no SQLite substitution.

## 2. Set up the project

```powershell
.\setup_local.cmd
```

The setup prompts for the DB connection, generates a strong Django secret and Fernet encryption key, installs dependencies, checks MySQL, applies migrations, and optionally creates your first clinic owner and fictional demos. It preserves an existing `.env` rather than overwriting it.

For an existing environment, set these values in the root `.env`:

```dotenv
DEBUG=True
PUBLIC_BASE_URL=http://localhost:3000
CSRF_TRUSTED_ORIGINS=http://localhost:3000
ALLOWED_HOSTS=localhost,127.0.0.1
MFA_REQUIRED=True
MFA_REQUIRED_ALL=True
TRUST_PROXY=False
```

Do not replace existing `SECRET_KEY`, `ENCRYPTION_KEY`, DB credentials, or integration credentials. In `frontend/.env.local`, use:

```dotenv
BACKEND_ORIGIN=http://127.0.0.1:8000
APP_ORIGIN=http://localhost:3000
TRUST_PROXY=false
```

Use **localhost**, consistently, in your browser. If you choose `127.0.0.1` instead, update both origin settings to match. Do not add wildcard trusted origins to work around a CSRF error.

## 3. Start and sign in

```powershell
.\start_local.cmd
```

Open **http://localhost:3000**. The launcher starts the Next dev server, Django backend on 8000, and the notification worker, and stops its own processes when you press Ctrl+C. It will not terminate an unrelated app occupying a port.

Create an owner if you skipped that step:

```powershell
.\.venv\Scripts\python.exe manage.py create_clinic_owner
```

Optional fictional demonstration:

```powershell
.\seed_demo.cmd
```

Read `.demo_credentials.txt` locally, store the generated credentials privately and remove that file when no longer needed. New local defaults require MFA for every staff role. Scan the QR code, enter the authenticator code and current password, then save the recovery codes. Existing MFA users use their existing authenticator.

## 4. Test a production frontend locally

Stop the combined launcher first. In separate terminals:

```powershell
# Terminal 1 — project root
.\.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000 --noreload
```

```powershell
# Terminal 2 — project root
cd frontend
npm.cmd ci
npm.cmd run build
npm.cmd start
```

```powershell
# Terminal 3 — project root
.\.venv\Scripts\python.exe manage.py process_notifications
```

Open `http://localhost:3000`. Keep `DEBUG=True` only for this HTTP localhost test. Real deployment uses HTTPS and `DEBUG=False`.

## 5. Automated tests

Configure an isolated `test_` database with a test account allowed to create/drop that schema, following the MySQL guide. Never point tests at live data.

```powershell
.\run_tests.cmd
cd frontend
npm.cmd ci --include=dev
npm.cmd run test:unit
npx.cmd playwright install chromium
```

Browser tests create fictional data and enrol a demo nurse in MFA. Run them **only against a disposable demo database**, after `seed_demo`, with the frontend/backend already running. Set `MFA_REQUIRED=False` in that disposable test environment for the initial demo logins; the suite separately tests MFA enrolment, login and replay rejection. Return the policy to `True` afterwards.

```powershell
npm.cmd run test:e2e
```

Use a freshly seeded disposable database for a clean repeat run, since the suite intentionally changes the demo nurse's MFA state. It verifies `is_demo` before mutations. Browser results are written to `frontend/test-results/`; do not publish those files or demo credentials.

## Troubleshooting

- **Node/npm not recognised:** install Node, close PowerShell and reopen it. On Windows use `npm.cmd` if PowerShell blocks `npm.ps1`.
- **mysqlclient installation error:** use supported 64-bit Python with a matching Windows wheel. Linux users need the MySQL development headers, a compiler and `pkg-config`.
- **Cannot connect to database:** confirm MySQL is running, host/port are correct, and the dedicated account can access the project schema.
- **CSRF/origin error:** match `APP_ORIGIN`, `PUBLIC_BASE_URL`, and the address bar. Reload to obtain a current CSRF token; do not disable protection.
- **502 clinic server unavailable:** check the Django terminal and `BACKEND_ORIGIN`.
- **Port occupied:** close the app using 3000/8000, or deliberately update the matching addresses. The launcher uses 3000/8000.
- **No reminders:** keep the worker running. Demo `preview` messages are not sent. Real SMTP/WhatsApp requires your production credentials and validation.
- **Lost authenticator:** use a recovery code. An operator can use the existing `manage.py reset_mfa USERNAME --reason "..."` command after verifying identity; it revokes sessions. Never share recovery codes with support.
