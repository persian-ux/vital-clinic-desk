"""Encrypted, bounded backup archive. No usable secret is written to command arguments."""

import os, io, json, tempfile, subprocess, zipfile, shutil
from contextlib import contextmanager
from pathlib import Path
from django.conf import settings
from django.core.management.base import CommandError
from cryptography.fernet import Fernet, InvalidToken

LIMIT = 250 * 1024 * 1024


@contextmanager
def client_options():
    db = settings.DATABASES["default"]

    def escape(value):
        return (
            str(value)
            .replace("\\", "\\\\")
            .replace('"', '\\"')
            .replace("\n", "\\n")
            .replace("\r", "\\r")
        )

    values = {
        "user": db["USER"],
        "password": db["PASSWORD"],
        "default-character-set": "utf8mb4",
    }
    if str(db["HOST"]).startswith("/"):
        values["socket"] = db["HOST"]
    else:
        values.update(host=db["HOST"], port=db["PORT"] or "3306")
    fd, path = tempfile.mkstemp(prefix="vital-mysql-", suffix=".cnf")
    try:
        os.chmod(path, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write(
                "[client]\n"
                + "\n".join(k + '="' + escape(v) + '"' for k, v in values.items())
                + "\n"
            )
        yield path
    finally:
        Path(path).unlink(missing_ok=True)


def fernet():
    key = os.getenv("BACKUP_KEY", "")
    if not key:
        raise CommandError(
            "Set a separate BACKUP_KEY Fernet key in the protected process environment before backup/restore. Do not pass it on the command line."
        )
    try:
        return Fernet(key.encode())
    except ValueError:
        raise CommandError("BACKUP_KEY is not a valid Fernet key.")


def executable(name):
    result = shutil.which(name)
    if not result:
        raise CommandError(
            f"{name} was not found in PATH. Install the matching MySQL client tools."
        )
    return result


def make_backup(output):
    cipher = fernet()
    output = Path(output)
    if output.exists():
        raise CommandError("Output already exists; backups are never overwritten.")
    with client_options() as config:
        args = [
            executable("mysqldump"),
            "--defaults-extra-file=" + config,
            "--single-transaction",
            "--quick",
            "--no-tablespaces",
            "--set-gtid-purged=OFF",
            "--column-statistics=0",
            settings.DATABASES["default"]["NAME"],
        ]
        result = subprocess.run(
            args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=180
        )
        if result.returncode:
            raise CommandError(
                "mysqldump failed. Check client/server compatibility and scoped database privileges. Sensitive output was suppressed."
            )
    if len(result.stdout) > LIMIT:
        raise CommandError(
            "Backup exceeds the 250 MB in-memory limit. Use the documented encrypted streaming operator workflow."
        )
    buf = io.BytesIO()
    total = len(result.stdout)
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("database.sql", result.stdout)
        z.writestr(
            "manifest.json",
            json.dumps(
                {
                    "format": 1,
                    "project": "Vital ClinicDesk",
                    "includes": "Database and private attachments; configuration and keys excluded",
                }
            ),
        )
        media = Path(settings.MEDIA_ROOT)
        if media.exists():
            for path in media.rglob("*"):
                if path.is_file() and not path.is_symlink():
                    total += path.stat().st_size
                    if total > LIMIT:
                        raise CommandError("Combined backup exceeds the 250 MB limit.")
                    z.write(path, "media/" + path.relative_to(media).as_posix())
    encrypted = cipher.encrypt(buf.getvalue())
    output.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as f:
        f.write(encrypted)
    return output


def restore_backup(source, database, media_output, confirm):
    import re, MySQLdb

    current = settings.DATABASES["default"]["NAME"]
    if (
        not re.fullmatch(r"vital_restore_[A-Za-z0-9_]+", database)
        or database == current
        or confirm != database
    ):
        raise CommandError(
            "Restore is restricted to a different empty vital_restore_* database. --confirm must exactly match it."
        )
    media_output = Path(media_output)
    if media_output.exists():
        raise CommandError(
            "Use a new media output directory; existing files are never overwritten."
        )
    source = Path(source)
    if source.stat().st_size > LIMIT * 2:
        raise CommandError("Encrypted file exceeds the restore size limit.")
    try:
        raw = fernet().decrypt(source.read_bytes())
    except InvalidToken:
        raise CommandError(
            "Backup authentication failed; wrong key or modified file. No data was restored."
        )
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        if sum(info.file_size for info in z.infolist()) > LIMIT:
            raise CommandError("Archive is too large.")
        for name in z.namelist():
            if (
                "\\" in name
                or name.startswith("/")
                or ".." in Path(name).parts
                or name not in ["database.sql", "manifest.json"]
                and not name.startswith("media/")
            ):
                raise CommandError("Unsafe archive member.")
        if json.loads(z.read("manifest.json")).get("format") != 1:
            raise CommandError("Unsupported backup format.")
        with client_options() as config:
            connection = MySQLdb.connect(read_default_file=config, database=database)
            try:
                with connection.cursor() as c:
                    c.execute("SHOW TABLES")
                    if c.fetchall():
                        raise CommandError(
                            "Target restore database is not empty. No changes made."
                        )
                result = subprocess.run(
                    [executable("mysql"), "--defaults-extra-file=" + config, database],
                    input=z.read("database.sql"),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=180,
                )
                if result.returncode:
                    raise CommandError(
                        "SQL restore failed. Inspect only the disposable target database; source data was not changed."
                    )
            finally:
                connection.close()
        media_output.mkdir(parents=True, exist_ok=False)
        for name in z.namelist():
            if name.startswith("media/") and not name.endswith("/"):
                path = media_output / Path(name).relative_to("media")
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(z.read(name))
    return database
