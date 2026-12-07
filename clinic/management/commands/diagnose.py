import sys, platform, re
from importlib.metadata import version
from django.db import connection
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Read-only, sanitised Python and actual MySQL server compatibility checks."

    def handle(self, *args, **opts):
        self.stdout.write(
            f"OS: {platform.system()} {platform.machine()} | Python: {platform.python_version()} | Django: {version('Django')} | mysqlclient: {version('mysqlclient')}"
        )
        if not (3, 12) <= sys.version_info[:2] < (3, 15):
            raise CommandError(
                "Use Python 3.12, 3.13 or 3.14."
            )
        if connection.vendor != "mysql":
            raise CommandError("MySQL is required; no SQLite fallback exists.")
        try:
            with connection.cursor() as c:
                c.execute(
                    "SELECT VERSION(), @@version_comment, @@default_storage_engine, @@character_set_database, @@sql_mode, @@transaction_isolation"
                )
                row = c.fetchone()
                self.stdout.write(
                    "Server: "
                    + str(row[0])
                    + " | Vendor: "
                    + str(row[1])
                    + " | Engine: "
                    + str(row[2])
                    + " | Charset: "
                    + str(row[3])
                    + " | Isolation: "
                    + str(row[5])
                )
                if "mariadb" in (row[0] + row[1]).lower():
                    raise CommandError(
                        "MariaDB detected. This build is validated for Oracle MySQL; do not silently substitute it."
                    )
                ver = tuple(
                    map(int, re.findall(r"^([0-9]+)\.([0-9]+)\.([0-9]+)", row[0])[0])
                )
                if ver < (8, 0, 16):
                    raise CommandError(
                        "MySQL 8.0.16 or newer is required for enforced CHECK constraints and locking support."
                    )
                if row[2].lower() != "innodb" or row[3] != "utf8mb4":
                    raise CommandError("Use an InnoDB, utf8mb4 project database.")
                if not any(
                    x in row[4] for x in ["STRICT_TRANS_TABLES", "STRICT_ALL_TABLES"]
                ):
                    raise CommandError("Strict SQL mode is required.")
                c.execute(
                    "SELECT CONVERT_TZ('2026-01-01 00:00:00','UTC','Asia/Karachi')"
                )
                self.stdout.write(
                    "MySQL named timezone tables: "
                    + (
                        "available"
                        if c.fetchone()[0]
                        else "not loaded; app uses Python zoneinfo and UTC range queries"
                    )
                )
                c.execute(
                    "SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=DATABASE() AND engine<>'InnoDB'"
                )
                if c.fetchone()[0]:
                    raise CommandError(
                        "A project table uses a non-transactional storage engine."
                    )
            self.stdout.write(
                self.style.SUCCESS(
                    "Environment and read-only database checks passed. Target-device results apply only on the device running this command."
                )
            )
        except CommandError:
            raise
        except Exception:
            raise CommandError(
                "Database check failed. Verify MySQL is running, DB_NAME exists, and the dedicated user has access. Passwords and connection strings are intentionally not printed."
            )
