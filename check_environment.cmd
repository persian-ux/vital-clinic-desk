@echo off
setlocal
cd /d "%~dp0"
py scripts\preflight.py
if errorlevel 1 echo Python launcher is unavailable. Install a supported Python 3.12-3.14 interpreter, then retry.
pause
