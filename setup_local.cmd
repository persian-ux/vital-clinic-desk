@echo off
cd /d "%~dp0"
py scripts\bootstrap.py
if errorlevel 1 pause
