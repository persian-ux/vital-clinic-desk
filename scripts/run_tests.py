import os, sys, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv

load_dotenv(ROOT / ".env")
name = os.getenv("DB_NAME", "vital_clinic")
test = os.getenv("DB_TEST_NAME", "test_vital_clinic")
if test == name or not test.startswith("test_"):
    raise SystemExit(
        "Refusing tests: DB_TEST_NAME must start with test_ and differ from DB_NAME."
    )
print("Tests will create/flush only the explicitly isolated schema:", test)
os.environ["VITAL_TEST_ALLOW"] = "1"
raise SystemExit(
    subprocess.call(
        [sys.executable, "manage.py", "test", "tests", "--keepdb", *sys.argv[1:]],
        cwd=ROOT,
    )
)
