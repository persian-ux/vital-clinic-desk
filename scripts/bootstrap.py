"""Set up the selected Python 3.12–3.14 and Node 22+ environment locally."""

import sys, subprocess, os, venv, getpass, secrets, json, platform
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.node_tools import SetupError, require_frontend, npm_command

TARGET = sys.version_info[:3]


def fail(text):
    raise SystemExit("\nSTOP: " + text)


def call(args, **kwargs):
    result = subprocess.run(args, cwd=ROOT, **kwargs)
    if result.returncode:
        fail(
            "A command failed. Resolve the error above and run setup again. Existing configuration was preserved."
        )


def main():
    if not (3, 12) <= sys.version_info[:2] < (3, 15):
        fail(
            f"Python {platform.python_version()} detected. Select Python 3.12, 3.13 or 3.14. No interpreter will be silently changed."
        )
    # Diagnose incomplete extraction before installing anything or creating settings.
    frontend = require_frontend(ROOT)
    install_frontend = npm_command("ci")
    target = ROOT / ".venv"
    exe = target / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if target.exists():
        if not exe.exists():
            fail(
                "Existing .venv is incomplete. Rename it, then rerun setup; no automatic deletion is performed."
            )
        check = subprocess.run(
            [
                str(exe),
                "-c",
                "import sys,json;print(json.dumps(list(sys.version_info[:3])))",
            ],
            capture_output=True,
            text=True,
        )
        if check.returncode or json.loads(check.stdout) != list(TARGET):
            fail(
                "Existing .venv uses a different Python. Rename it and rerun setup with your selected Python version."
            )
    else:
        venv.EnvBuilder(with_pip=True).create(target)
    call(
        [
            str(exe),
            "-m",
            "pip",
            "install",
            *(["--only-binary=mysqlclient"] if os.name == "nt" else []),
            "-r",
            "requirements/base.txt",
        ]
    )
    env = ROOT / ".env"
    if not env.exists():
        print(
            "Use the dedicated database and user from docs/MYSQL_SETUP.md. Setup never changes root authentication or drops databases."
        )
        host = input("MySQL host [127.0.0.1]: ").strip() or "127.0.0.1"
        port = input("MySQL port [3306]: ").strip() or "3306"
        name = input("Project database [vital_clinic]: ").strip() or "vital_clinic"
        user = input("Project database user [vital_app]: ").strip() or "vital_app"
        password = getpass.getpass("Database password (hidden): ")
        import re

        if not re.fullmatch(r"[A-Za-z0-9_]+", name) or not port.isdigit():
            fail("Use a simple database name and numeric port.")
        if user.lower() == "root":
            fail("Use a dedicated database user, not root. See docs/MYSQL_SETUP.md.")
        encryption = subprocess.check_output(
            [
                str(exe),
                "-c",
                "from cryptography.fernet import Fernet;print(Fernet.generate_key().decode())",
            ],
            text=True,
        ).strip()

        def quote(value):
            return "'" + str(value).replace("\\", "\\\\").replace("'", "\\'") + "'"

        values = {
            "DEBUG": "True",
            "SECRET_KEY": secrets.token_urlsafe(48),
            "ENCRYPTION_KEY": encryption,
            "ALLOWED_HOSTS": "127.0.0.1,localhost",
            "DB_NAME": name,
            "DB_USER": user,
            "DB_PASSWORD": password,
            "DB_HOST": host,
            "DB_PORT": port,
            "DB_TEST_NAME": "test_" + name,
            "PUBLIC_BASE_URL": "http://localhost:3000",
            "CSRF_TRUSTED_ORIGINS": "http://localhost:3000",
            "MFA_REQUIRED_ALL": "True",
            "MFA_REQUIRED": "True",
        }
        fd = os.open(env, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write("\n".join(k + "=" + quote(v) for k, v in values.items()) + "\n")
    print("Installing frontend dependencies in:", frontend)
    if subprocess.run(install_frontend, cwd=str(frontend)).returncode:
        fail("Frontend dependency installation failed.")
    local_env = frontend / ".env.local"
    if not local_env.exists():
        local_env.write_text((frontend / ".env.example").read_text(), encoding="utf-8")
    call([str(exe), "manage.py", "diagnose"])
    call([str(exe), "manage.py", "migrate", "--noinput"])
    call([str(exe), "manage.py", "check"])
    if (
        input("Create your first real clinic and owner now? [y/N]: ").strip().lower()
        == "y"
    ):
        call([str(exe), "manage.py", "create_clinic_owner"])
    if (
        input("Add optional fictional demo clinics for testing? [y/N]: ")
        .strip()
        .lower()
        == "y"
    ):
        call([str(exe), "manage.py", "seed_demo"])
    print("\nSetup complete. Run start_local.cmd and open http://localhost:3000 .")
    print(
        "Local demo logins, if generated, are in .demo_credentials.txt. This file is private."
    )


if __name__ == "__main__":
    try:
        main()
    except SetupError as exc:
        fail(str(exc))
    except OSError as exc:
        fail(f"A setup command could not start: {exc}\nCheck that the complete ZIP is extracted into a normal local folder. Existing settings were preserved.")
    except KeyboardInterrupt:
        fail("Setup cancelled. Existing files preserved.")
