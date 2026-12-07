# Troubleshooting

| Symptom | Resolution |
|---|---|
| WinError 267 during npm setup | Restore the complete frontend folder and use the updated launcher: see WINDOWS_SETUP_FIX.md in the project root. Your existing .env is preserved. |
| Python not detected | Run `py -0p`; explicitly select your installed Python 3.12–3.14. The original Python 3.14 target remains supported; this migration was tested on 3.12.14. |
| Existing .venv is incompatible | Rename it and rerun setup. No global installation is changed. |
| mysqlclient wheel unavailable | Confirm a supported 64-bit CPython on Windows; inspect upstream supported wheels/build prerequisites. No SQLite fallback is provided. |
| MySQL access denied | Check host-specific account, dedicated username/password, service state and database grants. Do not give the runtime account root privileges. |
| Unknown database | Create the project schema using MYSQL_SETUP.md before setup. |
| Cannot create tables during setup | Run migrations with the scoped migration account; use the runtime account afterwards. |
| Port 3000 or 8000 is occupied | Close another Vital launch or identify the listener using `netstat -ano`. Do not kill an unrelated process blindly. |
| Pending migrations | Stop local services, use migration credentials and run `python manage.py migrate`. |
| No available times | Check service/doctor/branch assignment, active flags, working weekday/effective dates, buffers, closure, horizon, minimum notice and existing reservations. |
| Appointment changed error | Reload; another edit altered the revision. Unsaved stale data is not applied. |
| Worker warning / no messages | Keep start_local.cmd open or run start_worker.cmd. Inspect Communications; preview is not external delivery. |
| Unconfigured SMTP/WhatsApp | Follow INTEGRATIONS.md; configure consent/contact channel and intended clinic. Retry only after correcting configuration. |
| Delivery uncertain | Reconcile with provider/manual contact; do not blindly resend. |
| Cannot approve a recall | Doctor role or explicit clinical permission is required in addition to recall/record scope. |
| Owner cannot read notes | Ownership does not imply clinical access; use an explicitly approved clinical grant. |
| Password reset email not received | SMTP may be unconfigured; an authorised operator uses reset_password.cmd. |
| Lost authenticator | Use a saved one-use recovery code or documented verified operator reset; do not turn off production enforcement. |
| CSRF error behind proxy | Use exact HTTPS origin, forwarded headers from only the trusted local proxy, and a fresh login page. Never disable CSRF as a fix. |
| Missing timezone | Install pinned tzdata; use IANA names, e.g. Asia/Karachi. |
| Demo data seems old | Seed dates are relative to the first run. Reruns intentionally preserve edits; add new demo visits or use a separate new disposable environment. |
| PDF Urdu display | Included DejaVu font and reshaping handle supported Urdu glyphs. Long mixed-direction typography should be checked with your actual content. |
| Browser shows older CSS | The service worker caches only the generic offline page. Rebuild Next.js after source changes; refresh or unregister an old worker in developer tools for local development. |

Read diagnostic output locally. Do not send `.env`, recovery codes, live patient files or provider keys in public support messages.

For Next.js gateway errors, confirm Django is running on 8000 and `frontend/.env.local` has the correct `BACKEND_ORIGIN`. For origin/CSRF errors, use the exact `APP_ORIGIN` in the browser (localhost and 127.0.0.1 are different origins). Never disable CSRF to fix an address mismatch.
