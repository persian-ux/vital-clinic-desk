import sys, os, platform, subprocess, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.node_tools import SetupError, require_frontend, npm_command, node_executable

print("READ-ONLY TARGET DEVICE REPORT")
print("OS:", platform.system(), platform.release(), platform.machine())
print("Selected Python:", platform.python_version(), sys.executable)
if os.name == "nt" and shutil.which("py"):
    subprocess.run(["py", "-0p"], check=False)
client = shutil.which("mysql")
if client:
    subprocess.run([client, "--version"], check=False)
else:
    print(
        "MySQL CLI not found in PATH. The actual server version is checked using the driver after setup."
    )
print(
    "Supported Python:",
    "PASS" if (3, 12) <= sys.version_info[:2] < (3, 15) else "Python 3.12–3.14 required",
)
exe = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
if exe.exists() and (ROOT / ".env").exists():
    subprocess.run([str(exe), "manage.py", "diagnose"], cwd=ROOT, check=False)
else:
    print(
        "Database server version: NOT YET VERIFIED. Run setup after creating a dedicated database/user."
    )

try:
    print("Frontend folder:", require_frontend(ROOT))
    subprocess.run([node_executable(), "--version"], check=False)
    subprocess.run(npm_command("--version"), check=False)
except SetupError as exc:
    print("Frontend setup:", exc)
