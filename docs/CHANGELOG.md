# Next.js migration changes

## Windows setup update — 17 October 2026

- Validate the extracted frontend before installation or environment creation.
- Invoke npm/Next JavaScript entry points with Node directly, preserving paths with spaces.
- Apply the same checks to setup, startup, diagnostics and browser-test launchers.
- Include explicit ZIP directory entries and preserve existing private settings during repair.
- Add eight focused regression tests; Linux launcher startup and shutdown verified.


## Product frontend

- Added Next.js App Router and React screen components for the original page families, preserving the established styling, brand, public routes and Django business workflows.
- Added a bounded same-origin gateway, explicit backend JSON presentation contract, reusable validated forms, slot selection, downloads, navigation and generic offline fallback.
- Added a standalone production build, local multi-process launcher, locked Node dependencies, Docker/Compose and conventional Linux service templates.

## Targeted backend security work

- Added strict image/PDF validation and safer XLSX parsing.
- Added shared request throttling and explicit trusted-proxy IP handling.
- Strengthened MFA enrolment, replay prevention and session invalidation; made all-staff enrolment policy configurable and enabled in generated settings.
- Added minimal, permission-checked data serialisation, controlled malformed-ID errors, generic public error responses and production configuration checks.
- Retained the original MySQL models/migrations and scheduling, billing, recall, CareBot and notification service logic. No schema migration is introduced.

## Verification and handover

- Retained the original 73 backend tests and added 27 migration/security regressions.
- Added browser workflows against the built Next.js app and a navigation-origin regression test.
- Updated local, deployment, migration and security documentation. Existing original evidence/screenshots are labelled as historical; new results are in TEST_REPORT.md.
- Release packaging excludes private settings, credentials, databases, uploads and build/dependency caches, and verifies a per-file SHA256 manifest.
