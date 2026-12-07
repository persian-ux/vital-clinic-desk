"""Build a clean, integrity-checked source ZIP; never ship local secrets/data."""
from hashlib import sha256
from pathlib import Path
import os
import zipfile
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT.parent / "Vital_ClinicDesk_NextJS_Secured.zip"
FOLDERS = {"clinic", "config", "templates", "static", "scripts", "requirements", "deploy", "docs", "tests", "frontend"}
ROOT_FILES = {".gitignore", ".dockerignore", ".env.example", ".env.production.example", "manage.py", "Dockerfile", "compose.yaml"}
FRONTEND_FILES = {"package.json", "package-lock.json", "next.config.mjs", "proxy.js", "playwright.config.mjs", "Dockerfile", ".dockerignore", ".env.example", "README.md"}
FRONTEND_FOLDERS = {"app", "components", "lib", "public", "scripts", "tests"}
SKIP = {"__pycache__", ".ruff_cache", ".pytest_cache", ".run", ".venv", "private_media", "staticfiles", "backups", "node_modules", ".next", "test-results", "playwright-report", ".git"}

files = []
for base, directories, names in os.walk(ROOT):
    directories[:] = sorted(d for d in directories if d not in SKIP and not (Path(base) / d).is_symlink())
    for name in sorted(names):
        path = Path(base) / name
        rel = path.relative_to(ROOT)
        if path.is_symlink() or path.suffix in {".pyc", ".log", ".sql", ".vitalbackup", ".zip"}:
            continue
        if (name.startswith(".env") or name.endswith(".env")) and not name.endswith(".example"):
            continue
        if name == ".demo_credentials.txt":
            continue
        if len(rel.parts) == 1:
            allowed = name in ROOT_FILES or path.suffix in {".md", ".cmd"}
        elif rel.parts[0] == "frontend":
            allowed = (len(rel.parts) == 2 and name in FRONTEND_FILES) or rel.parts[1] in FRONTEND_FOLDERS
        else:
            allowed = rel.parts[0] in FOLDERS and not any(p.startswith(".") for p in rel.parts[1:])
        if allowed:
            files.append((path, rel))

secrets = []
for env_file in [ROOT / ".env", ROOT / "deploy/backend.env", ROOT / "deploy/compose.env", ROOT / "frontend/.env.local"]:
    if not env_file.exists():
        continue
    for key, value in dotenv_values(env_file).items():
        if value and len(value) >= 8 and any(word in key for word in ("PASSWORD", "TOKEN", "KEY", "SECRET")):
            secrets.append(value.encode())
credentials = ROOT / ".demo_credentials.txt"
if credentials.exists():
    secrets.extend(line.partition(" : ")[2].strip().encode() for line in credentials.read_text(encoding="utf-8").splitlines() if " : " in line)

manifest = []
temporary = OUTPUT.with_suffix(".zip.tmp")
try:
    with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        directories = {Path("Vital-ClinicDesk")}
        for _, rel in files:
            directories.update(Path("Vital-ClinicDesk") / parent for parent in rel.parents)
        for directory in sorted(directories, key=lambda p: (len(p.parts), p.as_posix())):
            archive.writestr(directory.as_posix() + "/", b"")
        for path, rel in sorted(files, key=lambda item: item[1].as_posix()):
            data = path.read_bytes()
            if any(secret and secret in data for secret in secrets):
                raise SystemExit(f"Refusing release: a local secret was found in {rel}.")
            archive.writestr("Vital-ClinicDesk/" + rel.as_posix(), data)
            manifest.append(sha256(data).hexdigest() + "  " + rel.as_posix())
        archive.writestr("Vital-ClinicDesk/RELEASE_MANIFEST.sha256", "\n".join(manifest) + "\n")
    with zipfile.ZipFile(temporary) as archive:
        assert archive.testzip() is None
        assert all(name.startswith("Vital-ClinicDesk/") and ".." not in Path(name).parts for name in archive.namelist())
        for entry in manifest:
            digest, name = entry.split("  ", 1)
            assert sha256(archive.read("Vital-ClinicDesk/" + name)).hexdigest() == digest
    temporary.replace(OUTPUT)
finally:
    temporary.unlink(missing_ok=True)
print(f"Created {OUTPUT.name}: {len(files) + 1} files, {OUTPUT.stat().st_size:,} bytes.")
print("Local secret scan, manifest and ZIP integrity: PASS")
print("SHA256:", sha256(OUTPUT.read_bytes()).hexdigest())
