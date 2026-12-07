# Architecture and data model

The application uses one cohesive Django app (`clinic`) with separate service modules rather than many thin apps. This keeps migrations and domain relationships explicit while preserving separation of concerns:

| Module | Responsibility |
|---|---|
| models.py | Owned entities, foreign keys, uniqueness/check constraints and immutable normal saves |
| access.py / middleware.py | Clinic resolution, role/record scope, security headers and session request context |
| services.py | Booking, rescheduling, transitions, recalls, invoices, payments and audit |
| views.py / public.py | Authenticated workflows and limited public/capability routes |
| notifications.py | Outbox, eligibility, leases and provider adapters |
| carebot.py | Approved local FAQ lookup and optional public-text AI explanation |
| imports.py / reporting.py | Bound validation/commit and shared screen/export datasets |
| pdf_documents.py / backup.py | Private generated documents and encrypted backup/restore |
| security.py | Rate limits, encrypted TOTP and recovery verification |
| management/commands | Setup, demo, worker, diagnostics, recovery, reconciliation and retention |

All clinical/operational entities derive from `Owned` and carry an organisation foreign key. The ownership validator checks owned FK relationships. Forms constrain M2M branch/service/user selections; service boundaries recheck permission and ownership. SQL operators can still bypass application checks, which is why reconciliation and restricted credentials matter.

Organisation has branches and memberships. Membership links a Django auth user to one organisation, role and branches. Doctor is an organisation-level identity with services/branches and optional user mapping; it is shared across branches for conflict protection. WorkingHours and Unavailability describe availability.

Patient has a clinic-unique random record number, demographics, active state, creator and contact preferences. Consent events include purpose, selected channel, source, actor and timestamp. Appointment links patient, clinician, branch, service and optional room, with time/fee/duration snapshots, state and revision. AppointmentEvent records history; ActionKey stores clinic-scoped idempotency.

Encounter is one-to-one with an attended appointment. Signed notes require Addendum records. Attachment paths are private UUID files. Recall carries a clinician-entered due date, approval, administrative owner/outcome and linked appointment.

Outbox links a patient and appointment/recall, purpose, selected channel, due time, revision/key, lease, state and provider reference. DeliveryAttempt stores outcomes; WorkerState stores heartbeat. Knowledge contains approved administrative content. BotSession/Message and Handover are separate from clinical notes.

Invoice has an immutable one-line service snapshot (InvoiceLine), discount/tax/total and one-to-one appointment. Payment entries distinguish payment, credit and refund with immutable amount/reason/idempotency key. Outstanding = total - credits - payments + refunds. ImportBatch temporarily stores actor-bound previews. Audit stores event metadata, not note bodies.

Migrations are included; do not use `makemigrations` as part of ordinary installation. Use `migrate`. To extend models, create a reviewed migration, test it on an isolated copy and back up before deployment.
