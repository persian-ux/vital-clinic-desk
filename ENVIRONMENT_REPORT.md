# Migration verification environment

Review date: **16 October 2026**. These observations describe the isolated Linux review environment, not the user's computer or a deployed production service.

| Component | Verified version / scope |
|---|---|
| Python | CPython 3.12.14, Linux x86_64; setup accepts explicitly selected Python 3.12–3.14 |
| Original Python target | The supplied archive targeted 3.14.7; it remains supported, but this review did not rerun on Windows or Python 3.14.7 |
| Django | 5.2.17, unchanged application pin |
| MySQL | Actual MySQL 8.0.46, InnoDB, isolated app/test schemas; no SQLite substitution |
| Database driver | mysqlclient 2.3.0, compiled successfully for the review interpreter |
| Node / npm | Node 24.19.0 / npm 11.9.0; project requires Node 22+ |
| Frontend | Next.js 16.4.2 / React and React DOM 19.3.1; exact lockfile supplied |
| Browser tooling | Node Playwright 1.56.1 with Chromium 141 (build 1194), headless |
| Frontend execution | Optimised Next production build and standalone Node startup |
| Local topology | Browser → Next localhost:3000 → Django 127.0.0.1:8000 → private MySQL test server |
| Container targets | Node 24 Alpine, Python 3.12 slim, MySQL 8.4, Caddy 2; configurations supplied, containers not executed |
| Windows / user's MySQL | Target-device execution not performed; preflight and setup scripts supplied |
| Live hosting/integrations | Not provisioned or tested; requires host/domain/credentials |

Next.js and React stable package versions were checked against package-registry dist-tags during this migration. Exact pins and the lockfile reproduce this release; they do not mean future security updates should be ignored. Review later advisories and test deliberate upgrades before deployment.

The MySQL server/driver, Python requirements and Node dependencies were exercised in an isolated environment with fictional records. No production credentials, local database files, generated demo logins, package caches, build output or private uploads are distributed in the source ZIP. Installing on another OS may require the documented MySQL client build prerequisites.
