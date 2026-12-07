"""Resolve Node tools without asking Windows to execute a .cmd shim directly."""

import json
from pathlib import Path
import shutil
import subprocess


class SetupError(RuntimeError):
    """An actionable local setup error, suitable for display without a traceback."""


def require_frontend(root):
    frontend = Path(root).resolve() / "frontend"
    required = ("package.json", "package-lock.json", ".env.example", "app/layout.jsx", "components/ClinicApp.jsx")
    missing = [name for name in required if not (frontend / name).is_file()]
    if not frontend.is_dir() or missing:
        raise SetupError(
            f"The Next.js frontend is missing or incompletely extracted at:\n{frontend}\n"
            "Extract the complete ZIP, including its frontend folder. "
            "Keep your existing .env and database. Missing files: " + ", ".join(missing)
        )
    return frontend


def node_executable():
    executable = shutil.which("node")
    if not executable:
        raise SetupError("Install Node.js 22 or newer, reopen the terminal, and retry.")
    try:
        result = subprocess.run(
            [executable, "-p", "JSON.stringify({path:process.execPath,version:process.versions.node})"],
            check=True, capture_output=True, text=True, encoding="utf-8", timeout=20,
        )
        runtime = json.loads(result.stdout)
        if int(runtime["version"].split(".")[0]) < 22:
            raise SetupError("Node.js 22 or newer is required.")
        node = Path(runtime["path"])
        if not node.is_file():
            raise SetupError("Node reported an unavailable executable. Repair your Node installation.")
        return str(node)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError) as exc:
        raise SetupError("Node could not start. Check node --version in this terminal.") from exc


def npm_command(*arguments):
    node = node_executable()
    node_dir = Path(node).parent
    candidates = [
        node_dir / "node_modules/npm/bin/npm-cli.js",
        node_dir.parent / "lib/node_modules/npm/bin/npm-cli.js",
    ]
    for name in ("npm.cmd", "npm"):
        shim = shutil.which(name)
        if shim:
            shim = Path(shim)
            candidates.append(shim.parent / "node_modules/npm/bin/npm-cli.js")
            resolved = shim.resolve()
            if resolved.name == "npm-cli.js":
                candidates.append(resolved)
    for cli in candidates:
        if cli.is_file():
            return [node, str(cli.resolve()), *arguments]
    raise SetupError("npm's JavaScript CLI was not found. Repair/install Node with npm included, then reopen the terminal.")


def next_command(frontend, *arguments):
    cli = Path(frontend) / "node_modules/next/dist/bin/next"
    if not cli.is_file():
        raise SetupError("Next.js is not installed. Run setup_local.cmd first.")
    return [node_executable(), str(cli), *arguments]
