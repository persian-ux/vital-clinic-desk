"""Run Django operator commands with an explicit protected environment file."""

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--env", default="/etc/vital/vital.env")
parser.add_argument("command", nargs=argparse.REMAINDER)
args = parser.parse_args()
if not Path(args.env).is_file():
    raise SystemExit("The protected environment file was not found.")
if not args.command:
    parser.error("A Django management command is required.")
load_dotenv(args.env, override=True)
if os.environ.get("DEBUG", "").lower() != "false":
    raise SystemExit("Production commands require DEBUG=False.")
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
from django.core.management import execute_from_command_line

execute_from_command_line(["manage.py", *args.command])
