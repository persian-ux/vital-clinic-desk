# Migration scope and compatibility

## Preserved

Django 5.2.17, the MySQL schema and migrations, tenant ownership, branch/doctor scopes, booking conflict locks and idempotency, appointment lifecycle, signed-note addenda, recall approvals, invoice/payment invariants, PDF reports, export protections, CareBot rules, consent checks, provider signatures and the worker remain the existing implementation. No production database or real patient information was supplied or modified.

All original application page families have React equivalents: login/MFA/password reset; dashboard; appointments and day/week calendar; patient records and forms; clinical notes and uploads; recalls; directories; invoices and payments; communications; CareBot inbox; reports; team/access; audit; settings; help; platform administration; public booking and CareBot; one-use appointment links; imports and validation previews.

The original styling, font assets, brand, route names and business copy were retained where practical. Small additions cover accessible React form errors, loading/network states and the invalid password-reset-link state. CSS is imported by Next.js; legacy imperative DOM interactions became React state/event handlers.

## Integration contract

The browser visits the original page paths on Next.js. React fetches `/api/clinic/<original-path>`; the root dashboard uses `/api/clinic/`. The Node gateway calls the private Django origin with `Accept: application/vnd.vital.page+json` and forwards only necessary cookies, content type, CSRF, origin/referrer and signed-webhook headers.

Existing Django view decorators and service authorization run first. The presentation adapter emits a versioned page discriminator, explicit data fields, permission-filtered navigation, bound form schemas, validation errors, Django messages and a masked CSRF token. Redirects become same-origin JSON navigation commands. File/CSV/XLSX/PDF responses remain authenticated streams.

The adapter never introspects a model's entire dictionary. Passwords, encrypted MFA secrets, recovery hashes, file storage paths, session tokens and unneeded clinical notes are excluded. The public bearer-link screen receives only its appointment details, without patient demographics. React outputs strings as text; there is no HTML injection API.

The original `/webhooks/whatsapp/` path remains available through Next.js and delegates to Django's signature validation. Direct API consumers that use the private Django service can continue using its existing paths. Keep that backend off the public network.

## Intentional security behavior changes

- New installations require MFA for every role; existing deployments can configure `MFA_REQUIRED`/`MFA_REQUIRED_ALL` explicitly. An enabled authenticator is always required at sign-in, even if enrolment policy is disabled.
- Sessions created before MFA enrolment/rotation are revoked on their next request. Enrolment is atomic, expires after ten minutes, rotates the session and consumes the verification counter.
- Added general, write, upload and export throttles. Existing login, recovery, chat and booking limits remain. Login throttling returns HTTP 429 with retry guidance.
- PDFs must parse correctly, be unencrypted, have at most 100 pages and contain no active scripts/actions, embedded files or interactive forms. Images must match their extensions, fit size/pixel limits, and are re-encoded to remove metadata/trailing payloads. This can reject files previously accepted by the weaker signature-only check.
- XLSX imports reject macro/embedded/external-link structures in addition to existing formula/size limits.
- Malformed record identifiers return controlled errors, and generic API failures do not expose debug tracebacks.

## Release and rollback

No new schema migration is required. Back up the DB and private media before release, preserve `ENCRYPTION_KEY`, stage the new code separately, install locked dependencies, run checks and test the staging origin. Switch the reverse proxy to Next.js only after acceptance. To roll back application code, restore the prior code/reverse-proxy configuration and compatible environment settings; do not reverse migrations or replace the database unnecessarily. MFA-related session stamps mean some users will need to sign in again.

The old HTML templates remain for private-backend diagnosis/regression compatibility. The public product uses Next.js. A standalone Node server and Python server are both required; this is not a static export or a rewrite of Django into Node.
