> Historical specification from the supplied archive. The current user request supersedes its frontend/framework, local-port and packaging constraints. See README.md and docs/MIGRATION_NOTES.md for this Next.js release. Its original business requirements remain reference material.

# Vital ClinicDesk + Vital CareBot — Complete Django Application Build Prompt

## 1. Assignment and final deliverable

Act as the senior Python/Django architect, full-stack developer, UI designer, database engineer and QA engineer for this project.

Build **Vital ClinicDesk + Vital CareBot**, a complete clinic appointment, patient administration and clinician-approved recall application for dental practices, specialist clinics and small clinic groups. Brand it discreetly as **by Digital Portal Official**.

Deliver an actual downloadable source-code ZIP named:

**Vital_ClinicDesk_CareBot_Django_MySQL_Ready_To_Run.zip**

The ZIP must contain one project directory named **Vital-ClinicDesk**, with README and Windows setup/start scripts directly inside it. Include implemented Django apps, HTML templates, CSS, vanilla JavaScript, MySQL migrations, tests, fictional sample data, local setup tools, deployment templates and documentation. Deliver a working application, not a design proposal, static dashboard, code snippets or a ZIP containing only instructions.

The initial target is a Windows computer running the app at **http://127.0.0.1:5000** with **Python 3.14.7, as specified by the user**, and the user's installed MySQL server version. The later deployment target is a supported Linux VPS, including a Hostinger VPS if selected. Preserve the same application and database design between local and production environments.

Proceed through implementation, testing, fixes and packaging. Make routine implementation choices and record them. Ask only for information that actually blocks progress. Preserve unrelated projects and existing databases. Do not publish the application, purchase services, send messages to real patients or import real patient data as part of building or testing.

## 2. Mandatory stack and installed-version compatibility

Use only this application stack:

- Backend: **Python 3.14.7** and a compatible supported Django release.
- Frontend: HTML5, CSS3, Django server-rendered templates and vanilla JavaScript.
- Database: MySQL using InnoDB, utf8mb4 and the Django ORM.
- Authentication: Django authentication and server-side sessions.
- Database driver: a driver supported by the selected Django/MySQL combination; prefer mysqlclient when compatible and installable on the target Windows interpreter.
- Background processing: a database-backed outbox and Django management commands; support a local worker and Linux systemd service/timer.
- Local server: Django's development server bound to 127.0.0.1.
- Production: Gunicorn behind Nginx on Linux, managed by systemd.
- PDFs and spreadsheets: Python libraries compatible with the selected interpreter, with a reliable Windows installation path.

Do not introduce PHP, Laravel, PostgreSQL, React, Next.js, Vue, Angular, TypeScript, a Node.js backend, a frontend build server, Docker, Redis or Celery as required dependencies. Do not silently substitute SQLite for MySQL, including in integration tests. A small vendored JavaScript utility is acceptable if justified, licence-compatible and usable without npm or a build process; prefer browser APIs and simple original JavaScript.

### Detect the real environment before selecting exact versions

**User-confirmed target: Python 3.14.7. This overrides the older Python preference in the supplied inventory reference. Do not silently substitute Python 3.12, 3.13 or another interpreter.** Record 3.14.7 as user-reported until preflight independently verifies it. The reference's Django 5.2 LTS and MySQL 8.4 LTS are preferences, not verified installed versions. Keep the user's actual compatible MySQL version; do not require 8.4 merely because the reference suggested it.

1. If running on the user's actual computer, inspect the OS, architecture, available Python interpreters, selected interpreter path, pip, existing project environment if any, Django installation if present, MySQL client and actual MySQL server version. Use read-only commands and the supplied database connection.
2. Distinguish the MySQL command-line client version from the database server version. Obtain the server version from an authenticated connection, such as SELECT VERSION(), and inspect its vendor, character set, storage engine and relevant SQL modes. Do not treat MariaDB as MySQL without disclosure.
3. On Windows, account for the Python launcher, virtual environments and PATH differences. Select the interpreter for Python 3.14, verify that its exact version is 3.14.7, and use that interpreter consistently through setup, pip, tests and startup. Check that an existing .venv uses the same required interpreter before reusing it.
4. If operating in a remote sandbox, do not claim its installed versions describe the user's Windows device. Build a read-only Windows preflight script and record target-device versions as unverified until supplied or measured.
5. Preserve the user's Python 3.14.7 and compatible installed MySQL release. Use a dedicated project virtual environment and compatible Django/dependency pins; do not change global packages or silently upgrade/downgrade Python or MySQL.
6. Select a current patched supported Django release compatible with Python 3.14.7 and the measured MySQL server. Prefer the supported 5.2 LTS line; Python 3.14 support was added in Django 5.2.8, so earlier 5.2 patches are unsuitable. Verify current compatibility and security patch status from official documentation, then pin the tested patch. Do not pin 5.2.8 solely because it was the first compatible patch. If the installed Django is incompatible, use a compatible project-local installation while preserving other environments.
7. If the installed combination is unsupported or insecure, identify the exact conflict and the smallest isolated change needed. Do not silently choose obsolete packages to make installation appear successful. Continue unaffected source work and mark the environment blocker accurately.
8. When target versions cannot be inspected, target Python 3.14.7 as explicitly requested, record MySQL as awaiting preflight verification, and make the installer check compatibility before changing anything. If the exact Python target is absent in the build environment, record that limitation and continue source work; do not describe tests on another interpreter as tests on 3.14.7. If it is absent on the user's device, show the observed versions and a clear diagnostic instead of silently selecting another one.

Create **ENVIRONMENT_REPORT.md** separating build-machine observations, user-device observations, assumed target versions, selected dependency pins and unresolved constraints. Record no passwords, tokens or private connection strings.

Pin tested dependency versions and separate base, development and Linux production requirements. Verify Python 3.14.7 compatibility of the MySQL driver, PDF/export packages, cryptography/authentication dependencies and all other native extensions. Prefer a compatible Windows wheel; if a driver requires build prerequisites, report the exact supported prerequisites without silently switching database engines or using an unsupported driver shim. Keep Gunicorn out of the Windows installation path. Include Windows timezone data where required. Do not dynamically install whichever dependency versions happen to be newest during every startup.

## 3. Product scope and boundaries

Implement these integrated modules:

1. Clinic organisations, branches, users and role permissions.
2. Doctors, services, rooms and availability.
3. Patient administration, contact preferences and consent records.
4. Appointments, public booking requests, rescheduling, cancellations and queue management.
5. Clinician-only encounter notes and authorised recall plans.
6. Reminder delivery, communication history and staff follow-up tasks.
7. Vital CareBot for administrative FAQs and booking assistance.
8. Basic service invoicing, manually recorded payments and receipts.
9. Dashboards, operational reports and permitted exports.
10. Knowledge-base management, settings, audit history and basic platform administration.

Default currency is PKR. Default display timezone is Asia/Karachi, configurable by clinic/branch. Store timestamp instants in UTC; use local dates for business-date fields and explain conversion rules. Format contact numbers consistently, including Pakistan country-code handling, without treating a phone number as unique patient identity.

First deliver a responsive browser application. Include optional browser PWA installation as specified below. A native Android/iOS app, pharmacy inventory, laboratory integration, insurance claims, telemedicine video calling, autonomous diagnosis and electronic prescribing are outside this version. Do not imply these exist through inactive menu items.

Core clinic operations and the local CareBot mode must work without external internet once dependencies and local assets are installed. Live AI, WhatsApp, SMS and SMTP delivery require their respective credentials, connectivity and provider setup; disclose their state visibly.

## 4. Organisation isolation, branches and roles

Support several independent clinic organisations in one deployment, with several branches per organisation. Use an explicit membership model and branch assignments.

Initial roles:

- Platform Administrator: clinic onboarding, manual plans, account status and platform health; no routine clinical-record browsing.
- Clinic Owner/Administrator: clinic settings, staff, branches, services and authorised operational reports; clinical-note access is a separate explicit permission, not automatically implied by ownership.
- Doctor/Clinician: assigned schedules, relevant patients, encounters and recall authorisation.
- Receptionist: patient demographics, appointment administration, check-in and approved administrative communications; no unrestricted clinical notes.
- Nurse/Assistant: assigned patient/queue tasks and only specifically permitted clinical fields.
- Accountant/Cashier: authorised invoice, payment and financial views; exclude unnecessary clinical details.
- Viewer: explicitly permitted aggregate operational reports.

Provide **PERMISSIONS_MATRIX.md** with server-enforced permissions for every module and action. Restrict by organisation, branch and clinician assignment where appropriate. Django superuser is an operator capability, not a normal clinic staff role.

Resolve the active organisation from authenticated membership. Never trust a submitted organisation, branch, patient or appointment identifier as proof of access. Validate ownership of related objects, including files, report filters, imports, exports, tasks, chatbot sessions and background jobs.

Patient identities must be separate between independent organisations. Within one organisation, authorised branches may share the patient identity according to permissions; appointment access alone must not expose all notes. Test identifier substitution in URLs and request bodies.

Create a separate platform administration area. Do not implement unrestricted support impersonation. Manual subscription/trial management may control user/branch limits without a billing gateway. Define expired-plan and suspended-account behaviour explicitly, preserving data and appropriate owner export access.

## 5. Interface and navigation

Create a polished clinic interface using white/off-white surfaces, dark slate text, restrained teal/blue accents and clear appointment-status colours. Prioritise readable tables, practical calendars and fast receptionist workflows. Bundle fonts, icons and required assets locally. Avoid external CDN dependencies for core screens.

The collapsible left sidebar must:

- Be approximately 250–270 pixels wide when open on desktop.
- Fully hide when closed, allowing the main content to expand.
- Keep its toggle available in the header.
- Reopen without losing the current form or page state.
- Persist only the harmless desktop open/closed preference in localStorage.
- Become an accessible mobile drawer with overlay, Escape dismissal, focus management and scroll locking.
- Highlight the active page and support expandable submenu groups.
- Respect reduced-motion preferences and include accessible labels and aria-expanded.

Navigation:

- Dashboard
- Appointments: calendar, list, booking requests, today's queue
- Patients
- Doctors and availability
- Services and rooms
- Encounters, where permitted
- Recalls and follow-ups
- CareBot: inbox, handovers, knowledge base
- Communications: outbox, history, templates
- Billing: invoices, payments, receipts
- Reports
- Users and permissions
- Audit history
- Clinic/branch settings
- Help

Hide unavailable actions and independently enforce access on the server. Include a branch selector, scoped search, notifications, breadcrumbs, pagination, useful empty states and clear validation errors. Every visible button must perform a real action. Dashboard figures must come from the database, not hardcoded examples.

Provide day/week/list calendar views with filters for doctor, branch, room and appointment status. Month navigation may use a simple grid. Drag-and-drop is optional; reliable accessible forms for booking and rescheduling are mandatory. Provide responsive printable receipts and appointment slips.

## 6. Patients, contacts and records

Patient administration must include:

- Organisation-scoped patient number allocated safely under concurrency.
- Name, optional date of birth, optional relevant demographic fields, contact information and address.
- Guardian/authorised contact relationship where applicable.
- Preferred language and contact channel.
- Separate contact permissions for appointment messages and clinician-approved recalls, with source, timestamp and withdrawal history.
- Emergency contact where supplied; do not assume an emergency contact can view medical records.
- Appointment history, invoices, permitted encounter history and authorised recall plans.
- Search by patient number, name or phone, limited by role and organisation.

Do not require CNIC or collect additional sensitive identifiers without a defined need. Several patients may share a family phone number. Offer a possible-duplicate warning instead of automatic merging. Patient merging is outside the first version unless implemented with explicit permissions and a complete audit trail.

Store uploads privately with size/type validation, safe filenames and authenticated downloads. Never expose a publicly enumerable patient-media directory. Preserve referenced records through archiving; document an operator-managed retention/deletion process rather than destructive routine deletion.

Clinical notes are created by authorised clinicians. Support draft and signed/finalised states, author, encounter date, timestamps and linked appointment. Signed notes are immutable through ordinary application workflows; corrections use linked dated addenda. Do not send clinical notes to CareBot or external AI by default.

## 7. Doctors, services and availability

Doctors have a clinic-level identity that can work at multiple branches. Model specialty, active status, assigned services, branch schedules, consultation duration and booking permissions.

Services have a name, duration, optional buffer before/after, configurable fee and active status. Snapshot the applicable duration and fee on appointments/invoices so later service edits do not rewrite history.

Availability includes weekly working hours, effective dates, breaks, branch holidays, clinician leave and one-off overrides. Check both clinician and room availability when a room is assigned. A doctor cannot be booked at two branches at overlapping times within the same clinic organisation.

Support configurable booking horizon, minimum notice, cancellation/rescheduling cutoff and slot increments. Use half-open intervals [start, end), with documented buffer treatment. Reject zero/negative duration and times outside allowed availability. Handle timezone offsets and invalid/ambiguous daylight-saving input for clinics that use other timezones.

Changing a schedule or entering leave must identify affected confirmed appointments. Provide an explicit staff resolution workflow; never silently delete, move or cancel patients' appointments.

## 8. Appointment state machine and MySQL-safe booking

Implement explicit states:

- Requested: awaiting staff confirmation; does not reserve capacity.
- Confirmed: reserved appointment.
- Checked in: patient has arrived.
- In consultation: visit started.
- Completed: visit ended.
- Cancelled: retain reason, actor and timestamp.
- No-show: authorised staff determination after the configured grace period.

Show requested bookings as unconfirmed on public and staff screens. Define allowed transitions, role permissions and which states block capacity. Prevent ordinary creation of past appointments and unreasonable early completion/no-show marking. Record appointment history and a schedule revision counter.

All booking paths must use one service layer: staff forms, public requests/confirmation, CareBot, imports and admin actions. A displayed available slot is provisional until the final transactional check succeeds.

### Required concurrency implementation

MySQL must be the actual database for booking correctness. Do not use PostgreSQL exclusion constraints or pretend MySQL supports them.

- Execute capacity-changing actions in database transactions.
- Lock persistent clinician/resource rows using select_for_update(), then recheck interval overlaps, leave, room capacity and appointment state before writing. Every competing booking path must acquire the same locks.
- Locking only existing matching appointments is insufficient when no matching appointment yet exists. Use stable resource rows that exist before the first booking.
- Keep clinician locks shared across branches for the same clinic-level doctor identity. A room lock is needed where room capacity is relevant.
- Acquire resource locks in a documented deterministic order. For rescheduling, include old and new resources and verify that the appointment still has the expected revision; safely reject or retry stale edits.
- Apply the same locking rules to leave/schedule changes that affect capacity.
- Use indexed, organisation-scoped queries and explicitly configure/test an isolation level compatible with the locking strategy.
- Handle deadlocks with bounded safe retries and meaningful user feedback.
- Use organisation-scoped idempotency keys for create/reschedule actions. Repeated identical requests return the existing result; a reused key with different data is rejected.
- Use database uniqueness for durable identities and outbox deduplication. Do not rely on MySQL partial unique indexes or nullable uniqueness to enforce active booking invariants.
- Recheck permissions and related-object organisation membership inside the service boundary.

Rescheduling must preserve the original appointment identity and audit history, increment the schedule revision, release old capacity and reserve new capacity atomically. Cancel old pending reminders and create the new revision's reminders in the same transaction. Cancellation must release capacity and invalidate unsent appointment reminders.

Confirming an appointment must atomically create the appointment event and its notification/outbox rows. Deliver external messages after commit. Use an outbox so a process crash between database commit and sending does not silently lose reminders.

## 9. Public booking and patient self-service

Provide a clinic/branch-branded public booking page exposing only approved services, availability and clinician information. Do not expose patient names, internal notes or appointment reasons through availability endpoints.

Collect minimal contact information and preferred appointment details. Apply rate limits, server validation and anti-abuse controls. The default local/offline public flow creates a **Requested** booking for receptionist confirmation. Display accurate confirmation wording.

When real contact verification is configured, support secure confirmation/cancellation/reschedule links with random, expiring, revocable tokens bound to the correct organisation and action. Store token hashes, limit attempts and revalidate availability on confirmation. GET requests must not perform destructive actions; require an explicit confirmation POST.

Knowing a phone number, patient number or appointment ID is not sufficient to view records or manage appointments. Do not expose clinical records through a public booking link. A full patient medical-record portal is outside this version.

If contact delivery is unconfigured, explain that self-service delivery is unavailable and offer a staff route. Do not show production verification codes publicly or mark a contact as verified merely because a form was submitted. A development-only local preview must be unmistakably labelled and disabled in production.

## 10. Reminders, recall plans and follow-up tasks

Appointment reminders support configurable offsets, such as 24 hours and 2 hours before the visit. Calculate due times from the appointment timezone and UTC instant. Define behaviour for appointments booked after an offset has already passed, quiet hours and reminders that would arrive after the visit; avoid sending a burst of obsolete messages.

Recall plans are distinct from appointment reminders. Only authorised clinicians can approve clinical recall content and timing. Include patient, responsible clinician, due date, administrative message template, preferred permitted channel, status and linked appointment when booked. Keep clinical reasons restricted.

Recall states: draft, approved, due, contacted, booked, completed, paused and cancelled, with explicit allowed transitions. Reception staff can contact patients and record outcomes within their permissions. The application must not invent a clinical recall interval or infer one with AI. Use a clinician-entered date or clinician-approved calendar interval.

Handle declined contact, wrong number, unsuccessful attempts, withdrawn permission and patients who already booked. Provide a staff work queue with due dates and owners. Creating a recall reminder does not create a confirmed appointment.

### Delivery engine

- Implement a MySQL-backed durable outbox, delivery attempts and provider references.
- Include pending, processing, retry, sent/accepted, delivered where verified, failed, cancelled and uncertain states as appropriate.
- Deduplicate by organisation, appointment/recall, schedule revision, channel and reminder type.
- Use transactional job claiming, recoverable leases, bounded backoff and a maximum retry count. Concurrent workers must not routinely send the same message twice.
- Recheck appointment revision, current state, channel configuration and current consent immediately before delivery.
- Handle the case where a provider accepts a message but the response is lost. Use provider idempotency/reconciliation where available; otherwise expose an uncertain state and avoid blind automatic resend. Do not claim exactly-once external delivery.
- Document that an already dispatched message cannot be recalled when the appointment changes; issue a separately tracked update where appropriate.
- Show channel failure in the staff UI and allow permission-controlled retry or manual follow-up.
- Never treat provider acceptance as proof of delivery.

Include **python manage.py process_notifications --once**, a long-running local worker option and documented production scheduling. The chosen implementation must keep working after the browser closes while its worker is running. Display stale-worker health warnings without exposing sensitive configuration.

## 11. Vital CareBot: functional local mode and optional live AI

Provide a patient-facing website chat widget and a staff handover inbox. Support English, Urdu Unicode/RTL presentation and curated Roman Urdu phrases appropriate to administrative tasks. Use clinic-specific approved content and test language behaviour; do not promise perfect translation.

CareBot must support:

- Clinic hours, location, available services, publicly approved fees and cancellation policy.
- Service/branch selection and real availability lookup.
- Collecting minimal contact details and submitting booking requests.
- Secure staff-assisted or verified self-service changes, following the same booking rules.
- Clear human handover with reason and staff ownership.
- Honest answers when knowledge is missing or integrations are offline.

### Mode A: fully usable local mode, no paid keys required

Implement a deterministic FAQ search and guided booking conversation backed by approved clinic content and database availability. Label it **Local assistant mode** in settings. It must perform real FAQ lookup, request creation and handover; do not use canned success responses disconnected from records or misrepresent it as a live language model.

Use fuzzy/keyword matching conservatively and a confidence threshold that falls back to explicit choices or staff handover. Administrative guided flows must still work when no AI or messaging provider is configured.

### Mode B: optional live language-model adapter

Implement a documented server-side adapter for one currently supported AI provider using its official API. Keep credentials in protected environment configuration, make the model configurable, and verify the provider documentation during implementation. Do not hardcode an obsolete model or call the AI provider from frontend JavaScript.

Require schema-validated tool requests for approved actions, organisation-scoped authorisation, timeouts, usage limits and safe fallback to local mode. Treat model output and knowledge content as untrusted. The model cannot run SQL, execute code, browse arbitrary URLs, change permissions or independently confirm a booking that has not passed backend validation.

Use approved administrative knowledge only. Send the minimum necessary data externally; do not send clinical notes, whole patient records or another patient's information. Separate bot transcripts from clinical notes, restrict access, configure retention and redact logs.

CareBot does not diagnose, prescribe, interpret results or decide urgency. Medical questions go to clinic staff. Provide a clinic-approved emergency notice and contact route without inventing a universal emergency number or giving treatment instructions. Administrative fees quoted by the bot must come from approved stored data.

Knowledge-base entries need draft/published status, category, language, authorised editor, version and last-reviewed timestamp. Include test questions and a preview before publication. Never reveal internal-only entries to public users.

## 12. Communication adapters and configuration

Implement in-app notifications and a local preview sink as working defaults. A preview must be labelled **Preview only — not sent**. Provide an SMTP adapter and an official WhatsApp Business Platform adapter with documented setup, webhook verification/signature validation, message-template configuration, timeouts and status handling. Keep secrets server-side and scoped to the intended clinic configuration.

An SMS adapter may be added only if implemented against a documented provider. Hide it or label it unavailable if it is not implemented. Do not use unofficial WhatsApp Web automation or browser scraping.

Do not manufacture delivery receipts, claim messages reached patients without provider evidence, or require paid credentials for core local acceptance tests. Use provider mocks for automated tests and separately label live delivery tests NOT RUN when credentials/approval are absent.

Prefer generic administrative messages without diagnoses or sensitive clinical context. Maintain separate consent and opt-out controls for each relevant purpose/channel, and enforce them again at send time. Validate webhook ownership, deduplicate incoming events and prevent out-of-order callbacks from corrupting delivery state.

Maintain one consistent **INTEGRATIONS.md** and environment-variable reference matching the code. Explain which external services require internet, paid accounts, approved templates, public HTTPS callbacks or additional configuration.

## 13. Basic billing and receipts

Implement service invoices, line items, authorised discounts, configurable tax rates, payments, credits/refunds and printable receipts. Use Decimal and server-side calculations with defined rounding. Snapshot fees and tax values when issuing an invoice. Do not hardcode changing tax rules or claim FBR integration.

Appointment creation/check-in/completion must not silently charge a card or create duplicate invoices. Provide one explicit invoice-issue operation with idempotency and a clear appointment relationship.

Record manual payments using Cash, Bank Transfer, Easypaisa, JazzCash and configurable Other methods. Label them manually recorded; no gateway verification is implied. Support partial settlement, allocate payments to invoices and prevent accidental over-allocation. Handle authorised credits and refunds without double-counting balances.

Issued invoices are immutable through normal edits; corrections use linked credit/void workflows with reasons. Generate organisation-scoped document numbers safely. Distinguish invoiced amounts from collected cash in dashboards.

## 14. Dashboards, reports, imports and exports

Provide actual-record dashboards with authorised clinic/branch/date filters:

- Today's requested/confirmed appointments, check-ins, waiting queue and completed visits.
- Cancellations and no-shows.
- Open booking requests and staff handovers.
- Due and overdue recalls, contacted patients and booked recalls.
- Reminder failures and worker health.
- Issued invoice totals, cash collected, refunds and outstanding balances where permitted.

Define every metric's date field, eligible statuses, denominator and timezone. For example, define no-show rate using a clearly specified completed appointment cohort and show cancellations separately. Define recall conversion and appointment utilisation instead of displaying unexplained percentages.

Reports must cover appointments by doctor/service/branch, daily queue, cancellations/no-shows, recall outcomes, communication status and financial summaries. Add authorised CSV/XLSX exports and downloadable PDF receipts/appointment slips. Exported totals must reconcile with filtered on-screen totals.

Include validated CSV/XLSX imports for patient demographics and approved administrative master data. Provide templates, preview, per-row errors, duplicate warnings and documented commit behaviour. Imported appointments, if supported, must use the same booking service and locks. Never import signed clinical notes or bypass authorisation through a generic bulk upload.

Bound import/export sizes, use background jobs where justified, neutralise spreadsheet formula injection and do not execute spreadsheet macros or formulas. Generated patient exports remain private and expire according to a configured policy.

## 15. Security and privacy implementation

Implement Django password validation, supported password hashing, CSRF protection, output escaping, server validation, session expiry, login throttling and generic authentication errors. Use no universal admin credentials. Provide secure staff invitation, account deactivation and password-reset/recovery flows.

Protect production with HTTPS, secure/HttpOnly session cookies, appropriate SameSite settings, allowed hosts, explicit CSRF origins, DEBUG=False and protected secrets. Include a supported TOTP option for privileged staff with enrolment, recovery and enforcement policy documented; never bypass it silently during recovery.

Enforce least-privilege database access, with separate deployment/migration and runtime privileges. The app must not require MySQL root credentials to run. Keep MySQL private on the server. Never print credentials in diagnostic output or include usable secrets in the ZIP.

Protect patient pages, files, exports and chatbot transcripts from shared/public caching. Do not store patient data, tokens or credentials in localStorage or IndexedDB. Validate uploads and download authorisation; prevent path traversal and executable uploads.

Audit record access to clinical notes and significant mutations, including organisation, actor, action, object reference, timestamp, request ID and reason. Avoid copying complete clinical text into general audit payloads. Make application audit records append-only; document the limit that privileged database operators are outside application-level immutability guarantees.

Provide encrypted backup instructions, key handling and a restore procedure tested on a disposable database. Limit logs to necessary operational information and avoid sensitive request bodies. Export/delete/retention actions require explicit permissions and must be documented. Do not label the application HIPAA/GDPR compliant or certified simply because these controls exist; deployment and jurisdiction-specific review remain separate.

## 16. PWA and offline behaviour

Include a manifest, local icons, install instructions and a service worker limited to public static assets and a safe offline fallback. Explain that browser installation is a PWA, not an EXE or APK.

Do not cache authenticated HTML, appointments, patient data, chatbot transcripts, reports or API responses. Do not queue clinical or booking writes offline. Display an accurate connection message when the application server is unreachable.

Local use without internet is possible only while local Python and MySQL are running and assets are installed. A deployed app requires connectivity to its server. Offline fallback does not mean offline appointment synchronisation has been implemented.

## 17. Architecture and database design

Use maintainable Django apps with clear boundaries, for example:

- accounts and organisations
- clinics and providers
- patients and encounters
- scheduling
- recalls
- communications
- carebot
- billing
- reporting and audit

Create a custom user model before initial migrations if required by the design. Core entities should include organisation, branch, membership, role assignment, clinician, service, room, working schedule, leave, patient, authorised contact, consent event, appointment, appointment event/revision, encounter, note addendum, recall plan, follow-up task, knowledge entry, bot session/message, handover, outbox message, delivery attempt, invoice, invoice line, payment/allocation, credit/refund and audit event.

Use service functions for booking, rescheduling, status transitions, recall approval, invoice issue and payment allocation. Keep authorisation and business calculations out of scattered templates and JavaScript. Index common organisation/branch/date/status lookups. Paginate lists and avoid N+1 queries.

Include a read-only health/reconciliation command that identifies conflicting bookings, invalid cross-organisation references, orphaned pending reminders, stale worker leases and invoice-balance inconsistencies. It must report problems without silently modifying patient data.

## 18. Windows setup and startup experience

Deliver these working scripts and commands:

- **check_environment.cmd**: read-only detection and sanitised compatibility report.
- **setup_local.cmd**: initial virtual environment, dependencies, configuration, connection checks and migrations.
- **start_local.cmd**: start the web application and required local notification worker with clear lifecycle handling.
- **start_worker.cmd**: independently run the worker for troubleshooting.
- **run_tests.cmd**: tests against an explicitly isolated MySQL test database.
- **create_clinic_owner.cmd**: create the first clinic and owner interactively.
- **reset_password.cmd**: authorised local administrator recovery without echoing the password.
- **python manage.py seed_demo**: optional idempotent fictional data.
- **python manage.py process_notifications --once**: one notification-processing pass.

Implement the scripts so they work from any current working directory and project paths containing spaces. Quote paths correctly and use the selected virtual-environment interpreter. Do not require PowerShell execution-policy changes; if PowerShell is used, document a safe supported route.

The installer must:

1. Detect and validate the selected Python and target database versions.
2. Create/reuse .venv without modifying global packages.
3. Install pinned platform-compatible dependencies.
4. Create .env only when missing and generate a random local secret.
5. Prompt safely for database configuration or read explicitly supplied environment values.
6. Provide a separate, clearly explained database/user creation procedure when required, scoped only to the new project database. Never alter existing root authentication or drop existing databases.
7. Check server connectivity, permissions, storage engine, charset and relevant timezone behaviour.
8. Run migrations, show actionable errors and stop on failure.
9. Guide the user through clinic/owner creation with their own password.
10. Offer optional fictional demo seeding without resetting existing records.
11. Explain startup at http://127.0.0.1:5000 and notification-worker status.

First-time setup requires dependency installation and a working MySQL connection; do not promise that extraction alone bypasses these prerequisites. Subsequent launches should use start_local.cmd without reinstalling the application. Detect port conflicts and duplicate worker starts; do not kill unrelated processes.

Document Python/PATH issues, driver wheel/build prerequisites, MySQL access denied, absent database, pending migrations, port conflicts, missing timezone data, worker not running, unconfigured integrations and forgotten passwords. The test runner must never use or flush the real clinic database. Separate test-database creation privileges from runtime privileges.

## 19. Production deployment package

Include a coherent Linux VPS deployment path, using the chosen supported Python/Django/MySQL versions. Verify current Hostinger support before finalising its instructions. A Django project is not deployed by uploading its ZIP into a conventional public_html folder.

Provide:

- Supported OS prerequisites and a non-root application account.
- Production dependency installation and protected environment configuration.
- MySQL setup, charset, private networking and restricted users.
- Migration and collectstatic commands.
- Gunicorn configuration and systemd web service.
- Worker service or timer, with retry/lease and restart behaviour matching the code.
- Nginx reverse proxy and static-asset configuration.
- Private authenticated media handling, with no public clinical-upload directory.
- Domain/DNS and HTTPS certificate steps.
- Firewall, logging, backup scheduling and health checks.
- Secure production checks, update procedure and migration-aware rollback guidance.
- Tested disposable-database backup/restore instructions.

Keep paths, filenames, ports, domain placeholders and environment variables consistent across scripts and documentation. Do not include fabricated credentials or claim actual deployment has happened. Distinguish source readiness from DNS, provider accounts, hosting credentials and production validation still required.

## 20. Demonstration data

Implement idempotent optional seeding using fictional data only:

- Two independent clinic organisations for isolation checks.
- Multiple branches and one clinician working across two branches within one organisation.
- Doctors, receptionists, cashier and owner with differing permissions.
- Services, rooms, working hours, leave and holidays.
- Fictional patients, including two family members sharing a contact number.
- Requested, confirmed, checked-in, completed, cancelled and no-show appointments.
- Due/overdue/paused recalls, handovers and demonstration outbox records.
- Partial payments and receipts with reconcilable figures.
- English, Urdu and Roman Urdu administrative FAQ examples.

Generate temporary credentials locally or request installer-supplied passwords. Do not publish universal demo logins. Demo records must never trigger real external messages; clearly label simulated delivery records and isolate demo sending from production providers. Rerunning the seed command must preserve unrelated and edited real data.

## 21. Required verification and acceptance tests

Run the tests available in the execution environment, fix failures and record evidence. Test observable behaviour rather than merely mirroring implementation.

Required areas:

- Fresh MySQL migrations, clinic/owner creation and startup.
- Authentication, logout, password recovery, account deactivation and configured MFA policy.
- Organisation, branch and role isolation across screens, writes, searches, reports, files, exports, jobs and CareBot.
- Shared family phone handling and scoped patient identifiers.
- Availability, breaks, leave, holidays, buffers and invalid duration.
- Adjacent bookings and variable-duration overlapping bookings.
- Simultaneous bookings for a previously empty time slot.
- Same-doctor overlap across two branches and assigned-room conflicts.
- Atomic reschedule failure preserving the original appointment.
- Stale edits, duplicate submits, cancellation and authorised state transitions.
- Public requests remaining unconfirmed until capacity is checked.
- Expired/replayed self-service tokens, rate limits and contact-verification failures.
- Signed-note immutability, addenda and restricted clinical access.
- Clinician-approved recalls, pause/cancel, opt-out and duplicate follow-up prevention.
- Reminder revision changes, failed sends, concurrent workers, stale leases and uncertain provider responses.
- Provider webhook signature, ownership and duplicate-event handling.
- Local CareBot FAQ/booking/handover without keys; live-provider adapter tested with mocks.
- Prompt-injection attempts not bypassing patient isolation, permissions or booking validation.
- Accurate integration-unconfigured and preview-only states.
- Invoice issue, partial payment, credit/refund rules and totals.
- Import errors, formula-safe spreadsheet export and private file access.
- PWA cache exclusions, offline message and accessible sidebar behaviour.
- Backup/restore and health checks on disposable data.

Use real MySQL, separate connections and transaction-aware tests for concurrency. SQLite success does not validate MySQL locking. Test simultaneous requests, not just two sequential calls. If MySQL cannot run in the agent environment, continue implementation and package runnable tests, but label this verification NOT RUN and do not claim the ZIP is fully validated.

### Numerical and workflow acceptance scenarios

Use a future working date relative to test execution to avoid fixtures that expire.

1. Configure one doctor with 30-minute appointments, no buffers and availability 09:00–12:00.
2. Two independent connections simultaneously book 10:00–10:30. Exactly one confirmed booking succeeds. The other receives a clear conflict and no success reminder.
3. Book 10:30–11:00 successfully. Reject 10:15–10:45 for that doctor. Confirm the same rules across two branches sharing the doctor identity.
4. Attempt to reschedule the first appointment into the occupied 10:30 slot. The original 10:00 booking and its reminders remain intact.
5. Reschedule it into a free 11:00–11:30 slot. Old pending reminders are invalidated, new-revision reminders are created once and 10:00 becomes available.
6. Repeat the identical reschedule request using its idempotency key. No extra revision, booking or message is created.
7. Cancel the appointment before a pending reminder is claimed. The worker must skip that obsolete reminder. Separately exercise the already-dispatched edge case and document its limits.
8. Create an approved recall due in one calendar month, contact the patient through preview mode and book a follow-up. Track the relationship without duplicating the recall or implying real message delivery.
9. Invoice a consultation for PKR 2,000 with zero tax/discount. Record PKR 500, then PKR 1,500. Outstanding balances must be PKR 1,500 and then zero; collected total must be PKR 2,000. Repeating a payment idempotency key changes nothing.
10. Log in as a receptionist from the other clinic organisation. Patient, appointment, document and file identifiers from the first organisation must remain inaccessible.

Perform browser checks at desktop, tablet and phone widths. Verify the dashboard, calendar, new appointment, reschedule conflict, patient permissions, recall queue, CareBot guided booking, expanded/closed sidebar and mobile drawer. Capture representative screenshots. Check keyboard operation, overflow, broken controls, browser errors and misleading success messages.

Record exact commands, versions, dates and outcomes in **TEST_REPORT.md**, using PASS, FAIL and NOT RUN. Distinguish mocked-provider tests from actual deliveries. Windows, live integrations or VPS checks unavailable in the build environment must be explicitly marked NOT RUN with reproduction commands. Never claim unexecuted tests passed.

## 22. Required project layout and documentation

Use this structure or an equally clear documented equivalent, keeping startup scripts at the project root:

```text
Vital-ClinicDesk/
  manage.py
  config/
  apps/
  templates/
  static/
  tests/
  requirements/
    base.txt
    development.txt
    production.txt
  scripts/
  deploy/
    nginx/
    systemd/
  docs/
  .env.example
  .env.production.example
  .gitignore
  check_environment.cmd
  setup_local.cmd
  start_local.cmd
  start_worker.cmd
  run_tests.cmd
  create_clinic_owner.cmd
  reset_password.cmd
  README.md
  QUICKSTART_WINDOWS.md
  ENVIRONMENT_REPORT.md
  TEST_REPORT.md
  REQUIREMENTS_CHECKLIST.md
```

Include the following under docs/ and link them from README:

- USER_GUIDE.md
- PERMISSIONS_MATRIX.md
- DATA_MODEL.md
- BOOKING_RULES.md
- RECALL_AND_NOTIFICATION_RULES.md
- CAREBOT_SETUP.md
- INTEGRATIONS.md
- SECURITY_AND_PRIVACY.md
- BACKUP_RESTORE.md
- TROUBLESHOOTING.md
- HOSTINGER_VPS_DEPLOYMENT.md
- RELEASE_NOTES.md
- THIRD_PARTY_LICENCES.md

Document the exact local startup sequence, database creation, owner setup, fictional demo option, stopping processes and account recovery. Include concrete receptionist, doctor, owner and cashier walkthroughs. The requirements checklist must identify each implemented requirement, its evidence/test and any remaining gap.

## 23. Packaging and delivery checks

Build the ZIP from the actual implemented project. Include migrations, templates, static assets, requirements, tests, scripts and deployment configuration. Exclude .venv, caches, real .env files, credentials, live database dumps, private uploads, sensitive logs, temporary exports and unrelated source files.

Before delivery:

1. Verify required files exist and documentation matches real commands.
2. Check migrations are complete, no unexpected model changes remain and application checks pass where executable.
3. Extract the ZIP into a fresh directory, including a path with spaces where supported.
4. Perform a clean installation/smoke check against a fresh disposable MySQL database where available.
5. Verify archive integrity, reject unsafe archive paths and calculate SHA-256.
6. Review REQUIREMENTS_CHECKLIST.md against working behaviour.
7. Disclose any remaining failures, NOT RUN checks and environment-specific setup.

Final response must provide the downloadable **Vital_ClinicDesk_CareBot_Django_MySQL_Ready_To_Run.zip**, a concise implemented-feature summary, selected versions, exact Windows setup/start commands, owner creation instructions, test results, checksum and the location of the deployment guide.

Do not use the phrases fully working, tested on Windows, deployment complete or production-ready without evidence matching that claim. Explain precisely what was implemented and verified. If external tools or context limits interrupt the work, preserve an implementation checklist and continue from it rather than returning a plan as the finished application.

## 24. Official references to verify while implementing

- Django Python compatibility: https://docs.djangoproject.com/en/5.2/faq/install/
- Django MySQL/database requirements: https://docs.djangoproject.com/en/5.2/ref/databases/
- Django transactions: https://docs.djangoproject.com/en/5.2/topics/db/transactions/
- Django row locking: https://docs.djangoproject.com/en/5.2/ref/models/querysets/#select-for-update
- Django deployment checklist: https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/
- Django security guidance: https://docs.djangoproject.com/en/5.2/topics/security/
- Hostinger framework support: https://www.hostinger.com/support/which-programming-languages-and-frameworks-are-supported-at-hostinger/
- Official WhatsApp Business Platform documentation: https://developers.facebook.com/docs/whatsapp/

Use official documentation for the actual versions selected. Verify current compatibility and provider requirements at implementation time. Keep assumptions, measured versions, live integrations and simulated tests clearly distinguished.

**Begin with environment discovery and implementation. Continue through meaningful verification and deliver the actual application source ZIP.**
