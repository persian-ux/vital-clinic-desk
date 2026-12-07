@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Run setup_local.cmd first.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" manage.py create_clinic_owner
if errorlevel 1 echo Command stopped. Review the diagnostic above.
pause
