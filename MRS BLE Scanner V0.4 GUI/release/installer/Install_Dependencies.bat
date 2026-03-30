@echo off
setlocal
set "SCRIPT_DIR=%~dp0"
set "ROOT_DIR=%SCRIPT_DIR%..\.."
cd /d "%ROOT_DIR%"

echo Installing dependencies for MRS BLE Scanner V0.4 GUI...
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo [ERROR] Dependency install failed.
  pause
  exit /b 1
)

echo.
echo [OK] Dependencies installed.
pause
