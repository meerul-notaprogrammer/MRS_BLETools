@echo off
setlocal
set "SCRIPT_DIR=%~dp0"
set "ROOT_DIR=%SCRIPT_DIR%..\.."
cd /d "%ROOT_DIR%"

echo ================================================================
echo Building MRS BLE Scanner installer...
echo ================================================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Python is not installed or not in PATH.
  pause
  exit /b 1
)

python -m pip install -r requirements.txt
if errorlevel 1 (
  echo [ERROR] Failed to install Python requirements.
  pause
  exit /b 1
)

python "%SCRIPT_DIR%generate_icon.py"
if errorlevel 1 (
  echo [ERROR] Failed to generate app icon.
  pause
  exit /b 1
)

pyinstaller --noconfirm --onefile --windowed --name "MRS BLE Scanner" --icon "assets\logo\MRS-Logo.ico" launcher.py --distpath "release\build-artifacts\dist" --workpath "release\build-artifacts\build"
if errorlevel 1 (
  echo [ERROR] EXE build failed.
  pause
  exit /b 1
)

set "ISCC_EXE="

for /f "delims=" %%I in ('where ISCC.exe 2^>nul') do (
  if not defined ISCC_EXE set "ISCC_EXE=%%I"
)

if not defined ISCC_EXE if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC_EXE=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined ISCC_EXE if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC_EXE=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not defined ISCC_EXE if exist "%LocalAppData%\Programs\Inno Setup 6\ISCC.exe" set "ISCC_EXE=%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"

if not defined ISCC_EXE (
  echo [ERROR] Inno Setup not found.
  echo Install Inno Setup 6 from https://jrsoftware.org/isdl.php
  echo Or add ISCC.exe to PATH.
  echo Then rerun this script.
  pause
  exit /b 1
)

"%ISCC_EXE%" "%SCRIPT_DIR%installer.iss"
if errorlevel 1 (
  echo [ERROR] Installer build failed.
  pause
  exit /b 1
)

echo.
echo [OK] Installer built successfully.
echo Output: release\build-artifacts\installer-dist\MRS BLE Scanner Setup.exe
pause
endlocal
