# Dedicated MySQL setup

Use MySQL Workbench or the installed MySQL CLI as an authorised database administrator. Replace password placeholders locally with strong unique passwords. These statements create only this project's database and dedicated accounts. Do not run them against unrelated database names.

```sql
CREATE DATABASE vital_clinic CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'vital_migrate'@'localhost' IDENTIFIED BY 'REPLACE_WITH_UNIQUE_MIGRATION_PASSWORD';
GRANT ALL PRIVILEGES ON vital_clinic.* TO 'vital_migrate'@'localhost';
CREATE USER 'vital_app'@'localhost' IDENTIFIED BY 'REPLACE_WITH_UNIQUE_RUNTIME_PASSWORD';
GRANT SELECT, INSERT, UPDATE, DELETE ON vital_clinic.* TO 'vital_app'@'localhost';
```

For first setup use `vital_migrate` in configuration so Django can create tables. After migrations succeed, change `DB_USER`/`DB_PASSWORD` to `vital_app` before routine use. Future migrations use the migration identity in a protected operator session; restart services on the runtime identity afterwards. No global privileges, root password changes, or `GRANT OPTION` are needed.

MySQL's account host must match the actual connection. Local Windows loopback commonly resolves to `localhost`; if your server distinguishes `127.0.0.1`, have the administrator create the narrowly scoped account for that host. Do not use `%` merely to bypass connection errors.

For optional developer tests, create **a separate empty schema** and account:

```sql
CREATE DATABASE test_vital_clinic CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'vital_test'@'localhost' IDENTIFIED BY 'REPLACE_WITH_UNIQUE_TEST_PASSWORD';
GRANT ALL PRIVILEGES ON test_vital_clinic.* TO 'vital_test'@'localhost';
```

Set `DB_TEST_NAME`, `DB_TEST_USER`, `DB_TEST_PASSWORD` in your protected `.env`. `scripts/run_tests.py` uses `--keepdb`; the test contents are disposable and will be flushed. Never name a real records database with this test name. The custom test runner refuses the runtime schema name and requires a `test_` prefix plus the explicit test-runner opt-in.

The application uses the Django MySQL backend and mysqlclient. It requests utf8mb4, read committed isolation and strict SQL mode without removing other server SQL modes. The server must default to InnoDB. Diagnostics also check existing project table engines. Application date ranges use Python zoneinfo and UTC; MySQL named timezone tables are reported but are not required for these queries.

The Windows installer prefers a prebuilt mysqlclient CPython 3.14 x64 wheel. ARM64 and 32-bit Windows were not validated. If no wheel is available for your architecture, stop and check upstream mysqlclient build instructions rather than switching to SQLite or a driver shim. Building on Windows can require a matching Microsoft C++ toolchain and MariaDB Connector/C (a client library, not a database-server substitution).
