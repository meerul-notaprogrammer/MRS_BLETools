@echo off
setlocal
cd /d "%~dp0"

REM Silent start: no terminal output, launcher shows GUI loading bar.
start "" pythonw launcher.py
exit /b 0
