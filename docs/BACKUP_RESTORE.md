# Encrypted backup and tested restoration

The backup command captures a transaction-consistent MySQL dump plus private attachment files and encrypts the archive with Fernet authenticated encryption. Configuration and keys are excluded. The built-in command is bounded to 250 MB uncompressed; use a reviewed streaming backup system for larger clinics. To coordinate DB and attachments exactly, pause application writes and the worker for the snapshot window.

## Create

Install matching `mysqldump` and `mysql` tools and put them in PATH. Use an authorised database identity with SELECT and necessary view/trigger rights; `--no-tablespaces` avoids global PROCESS privilege. The application never prints its database password or includes it in process arguments; a short-lived private client options file is deleted afterwards.

Generate a separate backup key locally:

```text
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Store it in a secure secret manager/off-server recovery location. Set `BACKUP_KEY` in the protected environment of the backup process (do not put it on a command line or inside the resulting archive). Then run:

```text
python manage.py backup_snapshot --output backups/clinic-YYYYMMDD.vitalbackup
```

Existing backup files are never overwritten. Copy the encrypted archive off the server with controlled access and test restoration regularly. Keep the protected `.env`/production environment and the MFA `ENCRYPTION_KEY` separately under encryption; the backup alone does not reconstruct those secrets.

## Restore only into a disposable database

The restore command refuses the current database, refuses nonempty target databases and requires an explicit `vital_restore_*` name. As the authorised MySQL administrator, create a new utf8mb4 database such as `vital_restore_check` and grant the restoration identity access only to it. Then set the same `BACKUP_KEY` and run:

```text
python manage.py restore_snapshot --input backups/clinic-YYYYMMDD.vitalbackup --database vital_restore_check --confirm vital_restore_check --media-output restored_media_check
```

The media output directory must not already exist. The command authenticates/decrypts the archive, validates archive paths and size, imports into the empty target, and restores attachments to the separate directory. A failed import may leave only this disposable target partly populated; the original database is untouched. Do not blindly retry against a nonempty target.

Validate counts, permissions, representative notes/documents and `reconcile` using a separate verification app configuration pointed to that restored schema. Purge restored sessions/review account credentials before a real recovery cutover. Repointing a production application is an explicit operator deployment decision after verification; this command never switches the live app automatically.

Historical validation recorded in the original supplied archive used only fictional data and a separate MySQL schema. That restoration was not repeated in this frontend migration review. Restored patient, appointment and invoice counts matched the original demo database (24, 32 and 8 before browser-test additions). The encrypted bytes did not contain the plain SQL. Repeat a restoration test on your chosen hosting environment before relying on backups.

For backups above the in-memory limit, use a maintained encrypted streaming backup service/tool with the same scoped MySQL identity, protected secret input, private attachments, off-server retention and regularly tested restoration. Do not pipe unencrypted SQL into public storage or retain plaintext temporary dumps.
