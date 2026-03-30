@echo off
setlocal
cd /d "%~dp0"

echo [DEV TEST] MRS BLE Scanner V0.4 GUI
echo.
python --version >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Python is not installed or not in PATH.
  pause
  exit /b 1
)

python -m pip install -r requirements.txt >nul
if errorlevel 1 (
  echo [ERROR] Failed to install required packages.
  echo Run: python -m pip install -r requirements.txt
  pause
  exit /b 1
)

python app.py
if errorlevel 1 (
  echo.
  echo [ERROR] App crashed during startup.
  pause
  exit /b 1
)
endlocal
