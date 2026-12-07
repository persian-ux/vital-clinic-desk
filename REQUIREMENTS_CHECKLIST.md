# Release scope / requirement mapping

This is the Next.js migration of the supplied source release. Verification is recorded separately from implementation; see TEST_REPORT.md.

| Area | Release status |
|---|---|
| Frontend and backend stack; localhost 3000 | Next.js 16.4.2 / React 19.3.1 frontend; Django 5.2.17 / MySQL retained; Python 3.12–3.14 supported |
| Windows setup / preflight / start / worker / recovery scripts | Implemented; native Windows execution remains target-device validation |
| Clinic/branch/role/clinician isolation | Implemented and automated tests |
| Platform status/limits metadata | Implemented; no routine clinical browsing / impersonation |
| Scheduling, availability, states, race protection | Implemented and actual MySQL concurrency tests |
| Public booking / self-service | Implemented requested workflow and expiring single-use staff-issued links; automatic contact verification is not claimed |
| Patient demographics/consent/archiving/private files | Implemented |
| Signed notes/addenda | Implemented; normal application immutability |
| Clinician recalls/staff work queue | Implemented |
| Outbox/preview/worker/retry/leases | Implemented; external exactly-once delivery not claimed |
| SMTP/WhatsApp | Implemented adapters; live provider delivery NOT RUN; one configured WhatsApp sender clinic per deployment |
| CareBot local mode | Implemented FAQ lookup + guided real booking form/availability + handover |
| Optional live AI | Implemented public FAQ restatement only; no autonomous tools or record access; provider-mocked tests |
| Billing / partial payments / credit/refund | Implemented one-service-line invoices, manual entries and PDF summary; no payment gateway or tax authority integration |
| Reports / exports | Implemented four report datasets, appointment breakdowns, CSV/XLSX, patient CSV, PDF appointment/invoice documents |
| Imports | Implemented patient demographics and services, preview/errors/explicit atomic commit; no appointment/clinical bulk import |
| PWA / offline | Generic offline fallback only; no cached clinic data or offline clinical/booking writes |
| Backups / restoration / reconciliation | Implemented encrypted bounded archive and disposable restore; original archive records a fictional-data restore; restoration not repeated in this migration review |
| Demo data | Implemented two clinics, fresh generated credentials, idempotent seed, forced preview sending |
| Security / audit / TOTP | Implemented controls and tests; no compliance certification or perfect-security claim |

## Deliberate boundaries and follow-on work

- The app groups domain code into one Django app with separate service modules. It does not use a separate app for every menu section.
- Calendar is day/week/list; month grid and drag/drop are not included. Schedule editing conservatively requires resolving future reservations first. Complex recurring-series override/exclusion editing is outside this initial release.
- Staff accounts are created with user-supplied passwords and secure manual sharing; an automated email invitation lifecycle is not included. Password reset works with configured SMTP.
- FAQ revision counters/editor/review dates are retained, but there is no full text-version archive or separate publication preview sandbox. Review the editor content before publishing and use the public preview afterwards.
- Reminder wording is implemented as generic administrative code templates; there is no unrestricted message-template designer. SMS is unavailable. Provider tokens are deployment configuration, not a multi-tenant secret vault UI.
- Finance is basic service invoicing, not full accounting. Invoices have one service line. Financial reporting shows invoice cohorts and settlement-to-date; a separate cashbook, FBR, inventory, claims and insurance are not included.
- Appointment utilisation percentage is not displayed; appointment counts and no-show/recall conversion metrics have explicit definitions. No ungrounded utilisation percentage is fabricated.
- Lists/imports/exports and the in-memory backup have documented bounds. Very large clinics need pagination/query/worker scaling work and an appropriate streaming backup system.
- No EXE/APK, native mobile app, autonomous medical advice, prescriptions, telemedicine, lab integration or patient medical-record portal is included.

Host configuration, real credentials, HTTPS/DNS, provider approval and a final production acceptance review are prerequisites to going live. This archive is not proof of a completed live deployment.
