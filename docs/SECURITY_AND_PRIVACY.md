# Security and privacy

See SECURITY_REVIEW.md for the migration changes and TEST_REPORT.md in the project root for current verification results.

## Implemented controls

- Server-resolved clinic memberships, role checks, branch/clinician filtering and related-record ownership checks. Scoped queries are used for screen, form, export, import and file access.
- Django password hashing and validation, generic login/reset messages, login/IP/account/MFA throttling, CSRF protection and output escaping.
- TOTP enrolment with password verification, encrypted TOTP secrets, replay-resistant counters and one-use hashed recovery codes. Generated settings require every staff role to enrol by default.
- HttpOnly session cookies, SameSite=Lax, 30-minute rolling session expiry; HTTPS-only cookies, SSL redirect and HSTS with DEBUG=False.
- CSP limiting scripts/styles/connects to the application, clickjacking denial, nosniff, private/no-store dynamic responses and no-referrer policy at the public gateway. Only the generic offline page is cached by the new service worker.
- Private file paths with UUID names; extension/signature/image validation, 5 MB bound, authenticated attachment downloads. PDFs are served as attachments. Content validation is not antivirus scanning; add an appropriate file scanner for a deployment that requires it.
- Transactional booking, unique request keys, immutable ordinary signed-note/invoice/payment workflows and append-only application audit events. Clinical note bodies and passwords are excluded from general audit reasons.
- Separate production runtime and migration identities; no app dependence on root. Capability/reset paths are redacted in application logs; the Nginx template disables access logging for dynamic application requests.
- Encrypted backup archive tooling with authentication and an empty disposable-database restore guard. TOTP encryption and backup keys are separate.

## Operational requirements

Set unique secrets, restrict filesystem ACLs, enable HTTPS, keep MySQL private, patch dependencies/OS and enrol all required staff before using real records. Do not expose the local Django development server to the internet. `.env` is configuration, not a public asset; omit it from version control, source ZIPs and shared support screenshots. The local demo credential file is intentionally generated at setup time; store passwords safely and delete that file afterwards.

Runtime patient data is protected by authentication and server/filesystem access controls. Full database/volume encryption is an operator setting, not field-level application encryption for all clinical text. Use encrypted disks and protected off-server backups. Restrict access to restore keys and preserve `ENCRYPTION_KEY` securely so existing MFA data remains decryptable.

Application-level immutability does not constrain a privileged SQL operator or a compromised application process. Do not describe this release as HIPAA/GDPR certified or perfectly secure. Independent deployment/security review and jurisdiction-specific retention/consent decisions remain necessary.

## Recovery and retention

Local operator password recovery: `python manage.py changepassword username`. MFA remains enabled. For lost authenticator/recovery codes, an authorised operator verifies identity independently and runs `python manage.py reset_mfa username --reason "Verified identity and approved recovery"`; the command requires a typed confirmation, audits the action per clinic and revokes that user's sessions. Production enrolment policy applies again. Do not remove MFA enforcement to work around a lost device.

`purge_transient` previews expired imports, capability links, throttle buckets and old closed chat sessions. Review output, then use `--apply`. It never deletes clinical, billing or audit records. `clearsessions` removes expired Django sessions. Routine patient removal is archiving; referenced records use protected foreign keys. A legal erasure/retention request needs a documented operator review, verified identity/authority, dependencies assessment and appropriate anonymisation/retention actions. No broad web-based delete endpoint exists.

Reports/files are delivered privately without server-side public export links. Downloaded files and backups are the recipient/operator's responsibility. Clinical notes never go to the optional AI adapter; only an approved public FAQ answer may go externally. Limit transcript collection and review published knowledge for sensitive content.
