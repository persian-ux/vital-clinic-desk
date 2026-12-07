"""Start local Next.js, Django and the existing preview/notification worker."""
import os, sys, socket, subprocess, time, signal
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.node_tools import SetupError, require_frontend, next_command
os.chdir(ROOT)

def main():
    if not (ROOT / ".env").exists():
        raise SystemExit("Run setup_local.cmd or python scripts/bootstrap.py first.")
    frontend = require_frontend(ROOT)
    frontend_command = next_command(frontend, "dev", "--hostname", "127.0.0.1")
    for port in (3000, 8000):
        with socket.socket() as sock:
            try: sock.bind(("127.0.0.1", port))
            except OSError: raise SystemExit(f"Port {port} is in use. Close the conflicting app; nothing was stopped.")
    for args in (["manage.py", "check"], ["manage.py", "migrate", "--check"]):
        if subprocess.run([sys.executable, *args], cwd=ROOT).returncode:
            raise SystemExit("Pre-start checks failed. Resolve the message above first.")
    from clinic.locking import LocalLock
    try:
        with LocalLock(ROOT / ".run" / "worker.lock"): pass
    except RuntimeError as exc:
        raise SystemExit(str(exc))
    children=[]
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    env={**os.environ, "NEXT_TELEMETRY_DISABLED":"1"}
    try:
        for args,cwd in [([sys.executable,"manage.py","process_notifications"],ROOT),([sys.executable,"manage.py","runserver","127.0.0.1:8000","--noreload"],ROOT),(frontend_command,frontend)]:
            children.append(subprocess.Popen(args,cwd=cwd,env=env,creationflags=flags,start_new_session=os.name != "nt"))
        print("Open http://localhost:3000 — keep this window open. Ctrl+C stops these services.",flush=True)
        while all(p.poll() is None for p in children): time.sleep(.5)
        if any(p.poll() not in (None,0) for p in children): raise RuntimeError("A service stopped. See its error above.")
    except KeyboardInterrupt:
        print("Stopping the local services…")
    finally:
        for p in children:
            if os.name == "nt":
                if p.poll() is None: p.send_signal(signal.CTRL_BREAK_EVENT)
            else:
                try: os.killpg(p.pid, signal.SIGTERM)
                except ProcessLookupError: pass
        for p in children:
            try: p.wait(timeout=8)
            except subprocess.TimeoutExpired:
                if os.name == "nt": p.kill()
                else:
                    try: os.killpg(p.pid, signal.SIGKILL)
                    except ProcessLookupError: pass
                p.wait()
if __name__ == "__main__":
    try:
        main()
    except (SetupError, OSError) as exc:
        raise SystemExit("STOP: " + str(exc)) from None
