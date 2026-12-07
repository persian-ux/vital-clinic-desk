# Verification — 16 October 2026

## Windows launcher update — 17 October 2026

The reported WinError 267 led to an early extraction check and direct Node execution of npm/Next JavaScript entry points. Eight additional launcher regression tests passed, including incomplete folders, preservation of existing settings, paths with spaces and the Windows npm directory layout. Real CLI execution and the updated Linux launcher (login, database, worker heartbeat, shutdown) passed. Native Windows execution remains untested. The application/security/browser results below are the 16 October baseline; product routes and business logic are unchanged by this launcher update. See WINDOWS_SETUP_FIX.md for repair commands.

The migration was tested in an isolated Linux environment with fictional data and **real MySQL 8.0.46**. No SQLite substitute, live patient database, external message delivery or production hosting was used. See `ENVIRONMENT_REPORT.md` for the exact tool versions.

| Check | Observed result |
|---|---|
| Django functional/security/concurrency tests | **100 passed**, 0 skipped; 101.790 seconds. Includes the original 73 tests and 27 additional migration/security tests. |
| Next.js production build | **Passed** with Next 16.4.2 / React 19.3.1; standalone server started successfully. Source formatting was followed by another successful build. |
| Navigation-origin regression | **1 passed**; hostile external/ambiguous navigation targets rejected. |
| Chromium end-to-end workflows | **8 passed**, 0 skipped, 0 flaky; approximately 2 minutes 20 seconds against the production build. |
| Screen/navigation review | 28 workspace routes, including form/directory/import/security pages; desktop 1440 px and phone 390 px. No JavaScript page errors in this screen sweep; mobile overflow, open/close and Escape navigation checks passed. |
| Local launcher smoke check | **Passed on Linux**: development browser hydration, login, MySQL connectivity, worker heartbeat and Ctrl+C cleanup of ports 3000/8000. Native Windows not executed. |
| Fresh MySQL schema | All existing migrations applied; optional demo seeding succeeded. |
| Original domain code comparison | Models, migrations, core services, access rules, CareBot logic, notification logic and URL definitions unchanged. Targeted adapters/security/configuration changes are described in the changelog. |
| Python syntax | Application, config, scripts and tests compiled successfully. |
| Django production configuration check | No errors. One intentional warning: `security.W021`, because HSTS preload is not enabled. HSTS itself is enabled; submitting a chosen domain to a browser preload list is a separate operator decision. |
| Dependency advisories | npm audit and Python package audit returned no known advisories for the checked release dependencies. Exact commands/scope below. |
| Release ZIP | Local secret scan, per-file SHA256 manifest and archive integrity checked by `scripts/package_release.py`; extraction validation recorded in `docs/extraction-check-results.txt`. |

## Eight browser workflows

1. Login, 28 workspace screens, production CSP/frame headers, mobile navigation and layout.
2. Patient creation/editing, phone validation, retained values, stored XSS displayed as inert text and SQL-injection-style search input.
3. Available slot selection, appointment creation, service invoice/payment and PDF/CSV/XLSX downloads.
4. CSV service import: preview, validation and atomic commit.
5. Public booking, local CareBot response, staff-issued management link, cancellation and rejection of reused links.
6. Cross-clinic denial, restricted staff role, missing CSRF token and hostile request origin.
7. Clinician access and rejection of a file disguised as a PDF.
8. Authenticator enrolment, one-use recovery-code login and rejection of the reused recovery code.

The final passing browser run was completed without test retries. Earlier harness corrections synchronised assertions with page loading and CSS transitions; missing browser binaries were installed before execution. New screenshots were inspected internally and are not included with patient/test data in the delivery. `docs/screenshots/` contains the original supplied reference images, labelled as historical evidence in `docs/legacy/README.md`.

## Backend security regression scope

The suite covers JSON response/form contracts, sensitive-field redaction, role/tenant/branch boundaries, read-only state, SQL injection inputs, XSS strings, CSRF rejection, request/upload bounds, rate-limit responses, malformed identifiers, MFA enrolment expiry and old-session invalidation, TOTP and recovery replay, PDF parsing/active-content rejection, image validation/re-encoding, and malicious spreadsheet structures.

The original suite also exercises scheduling conflicts and real simultaneous MySQL transactions, idempotency, state transitions, permissions, billing arithmetic, imports, recall/notification rules, signed webhook/provider mocks and CareBot restrictions. Expected HTTP 400/403/404/429 responses in negative tests are assertions, not ignored failures.

## Reproduce

1. Follow `QUICKSTART_WINDOWS.md` or the README and use a disposable app database. Use the production frontend build for CSP/browser verification.
2. Create a **separate** `test_` schema and scoped test identity from `docs/MYSQL_SETUP.md`. Set `DB_TEST_NAME`, `DB_TEST_USER`, `DB_TEST_PASSWORD` privately. Run `python scripts/run_tests.py` (or `run_tests.cmd`). The safe runner refuses the runtime schema and retains only the disposable test schema between runs.
3. Inside `frontend`, run `npm ci --include=dev`, `npm run test:unit`, `npm run build`, and `npx playwright install chromium`. Start Django and the built Next server using the documented local commands.
4. Seed only fictional demo data. The browser suite reads locally generated `.demo_credentials.txt`, checks demo status and changes demo records. Set `MFA_REQUIRED=False` only in this disposable test instance for the initial logins; the suite then enrols the demo nurse and tests MFA. Run `npm run test:e2e`. A clean rerun needs fresh disposable fixtures because MFA enrolment and booking/import writes persist. Do not run this against real records.

Audit commands used:

```text
npm audit --include=dev --json
python -m pip_audit -r <flattened-base-and-production-pins> --no-deps --disable-pip --format json
```

The Python input combined all pins in `requirements/base.txt` and the Gunicorn production extra. `--no-deps` uses those explicit direct/transitive pins; it is not an audit of every tool on the host. The npm check uses the delivered lockfile. Advisory results are point-in-time checks; they are not exhaustive vulnerability testing, and should be rerun before deployment.

## Not executed in this review

Native Windows launchers and the user's installed environment; Docker image builds/Compose/systemd/Nginx/Caddy runtime; production DNS/TLS; real SMTP, WhatsApp or AI-provider delivery; external penetration testing; antivirus scanning; high-volume load tests; regulatory certification; and a fresh backup/restore exercise. Existing backup code and historical results are retained, but the chosen deployment needs its own restoration check.

Run the staging acceptance steps in `docs/DEPLOYMENT.md` with the final host, domain and credentials. The ZIP is a tested source release with deployment configuration, not an already provisioned live service or a guarantee of perfect security.
