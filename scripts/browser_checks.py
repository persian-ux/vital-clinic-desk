"""Run the Next.js browser suite against a local disposable demo installation."""
import argparse
import os
from pathlib import Path
import sys
import subprocess
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.node_tools import SetupError, require_frontend, npm_command
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--base-url", default="http://localhost:3000")
args = parser.parse_args()
url = urlsplit(args.base_url)
if url.scheme != "http" or url.hostname not in {"localhost", "127.0.0.1", "::1"} or url.port != 3000 or url.username or url.password or url.path not in {"", "/"} or url.query or url.fragment:
    raise SystemExit("Use a local disposable demo installation on port 3000.")
try:
    frontend = require_frontend(ROOT)
    command = npm_command("run", "test:e2e")
except SetupError as exc:
    raise SystemExit(str(exc)) from None
print("The browser suite changes fictional demo records and enrols demo.nurse in MFA.")
print("Start the local servers and read QUICKSTART_WINDOWS.md before running it.")
raise SystemExit(subprocess.call(command, cwd=str(frontend), env={**os.environ, "E2E_BASE_URL": args.base_url.rstrip("/")}))
