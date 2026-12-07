# Security review — Next.js migration

Reviewed 16 October 2026 against the supplied application and isolated fictional MySQL data. This is a source review with automated regression and browser checks, not a claim that every possible vulnerability or deployment risk has been eliminated. Tests and their actual results are recorded in `TEST_REPORT.md`.

## Scope and changes

| Area | Protection and verification |
|---|---|
| SQL injection | Existing Django ORM queries and scoped querysets are retained. Hostile login/search inputs are tested as data, not query syntax. New IDs are parsed before lookup; no raw SQL string concatenation was introduced. |
| XSS | React renders data as text; there is no `dangerouslySetInnerHTML` or embedded legacy HTML. The production page CSP uses a fresh nonce and disallows inline/eval scripts. Stored markup payloads, escaped form values and minimal JSON exports are covered. |
| CSRF | Unsafe browser requests must match the configured public origin at the Node gateway and pass Django CSRF validation. Cookies retain HttpOnly session and SameSite protections, with Secure in production. Signed WhatsApp callbacks retain their narrowly scoped exemption and HMAC verification. |
| Access control | Existing role, clinic, branch, clinician and read-only checks remain on Django routes and services. JSON is produced after those checks. Cross-clinic, cross-branch and role denials are tested; presentation serializers explicitly omit secrets and unnecessary clinical text. Public management links return only necessary appointment fields. |
| Uploads | Requests are capped at 6 MB; documents at 5 MB with one file per request. Extensions and content must agree. Images are verified, pixel-bounded and re-encoded to remove metadata/trailing payloads. PDFs must parse, be unencrypted and bounded in page/object count, with active content/embedded files rejected. Private authenticated downloads retain access checks. |
| Imports | Existing bounded CSV/XLSX preview and transactional commit remain. XLSX files with VBA, external relationships, embedded objects or unsafe XML are rejected. Existing expansion/row/formula protections and ownership checks remain. |
| Rate limiting | Transactional database counters are shared across Python workers. General reads: 300/minute; mutations: 60/minute; imports/attachments: 10/5 minutes; exports: 20/minute. Existing login/MFA/public booking/chat/reset/provider-specific limits remain. Limit responses use 429 and Retry-After. Trusted client-IP headers require explicit proxy configuration. |
| MFA | Existing authenticator TOTP and hashed recovery-code storage are retained and strengthened. Enrolment requires the password and code, expires after 10 minutes and consumes its first code. Verification locks the profile row; TOTP/recovery replays are rejected. MFA session stamps invalidate sessions created before enrolment or secret rotation. Generated settings require MFA for all staff roles. |
| Sessions and caching | Existing short-lived server sessions, password validation and logout remain. Private API/page responses are no-store. The service worker caches only a generic offline page, never clinic data; old application caches are removed. The browser persists only the navigation preference. |
| Gateway and deployment | The Node gateway targets only the configured private backend, bounds bodies and timeouts, rejects unsafe paths/redirects, and forwards only necessary headers. Backend errors exposed to the browser are generic. Production requires HTTPS and explicit hosts. Node/Python/database remain private behind the supplied ingress. |
| Dependencies | Next/React are pinned with a lockfile; Django stays on its supplied patched release. Added PDF/XML parsers are pinned. Registry vulnerability checks and their exact scope are recorded separately; absence of advisories is not proof of absence of flaws. |

## Important implementation files

- `clinic/presentation.py`: allow-listed model fields and form schemas; password fields never echo values.
- `clinic/middleware.py`, `clinic/security.py`, `clinic/views.py`: request controls, role/MFA enforcement and enrolment/login.
- `clinic/uploads.py`, `clinic/imports.py`: document and spreadsheet validation.
- `frontend/app/api/clinic/[[...path]]/route.js`, `frontend/proxy.js`: fixed-origin gateway and nonce CSP.
- `tests/test_next_security.py`, `tests/test_workflows.py`, `frontend/tests/`: reproducible regression coverage.

## Operational boundaries

PDF structural checks and image rewriting reduce active-content risk but do not replace a malware scanning service. No antivirus engine or external file scanning service is bundled. Archives, scripts, executable documents and unsupported types are intentionally rejected. The stricter PDF policy also rejects PDF forms and password-protected PDFs; users must upload a plain, unencrypted document.

Application rate limits are not DDoS protection. Use appropriate network/request limits at the hosting ingress and monitor resource use. Forwarded-IP trust must match the actual deployment; exposing the application ports would undermine the intended proxy boundary. A managed WAF or malware scanner can be added when the host is selected.

MFA relies on the private encryption key and accurate system clocks. Preserve that key across upgrades and keep recovery codes separate from account passwords. These changes do not implement a new automated MFA reset flow; recovery remains explicit and controlled.

SMTP, AI, WhatsApp, production certificates, server hardening, backup schedules and real records were not tested against live external services. Run the deployment acceptance checks with the selected host and approved test data. No compliance certification is implied.

## Reference guidance

- Next.js CSP/nonce guidance: https://nextjs.org/docs/app/guides/content-security-policy
- Next.js security update reviewed: https://nextjs.org/blog/nextjs-security-update-october-14-2026
- Django CSRF: https://docs.djangoproject.com/en/5.2/ref/csrf/
- OWASP upload guidance: https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html
