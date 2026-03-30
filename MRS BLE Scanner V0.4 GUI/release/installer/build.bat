@echo off
setlocal
set "SCRIPT_DIR=%~dp0"
set "ROOT_DIR=%SCRIPT_DIR%..\.."
cd /d "%ROOT_DIR%"

python -m pip install -r requirements.txt
if errorlevel 1 exit /b 1

python "%SCRIPT_DIR%generate_icon.py"
if errorlevel 1 exit /b 1

pyinstaller --noconfirm --onefile --windowed --name "MRS BLE Scanner" --icon "assets\logo\MRS-Logo.ico" launcher.py --distpath "release\build-artifacts\dist" --workpath "release\build-artifacts\build"

if errorlevel 1 (
  echo Build failed.
  exit /b 1
)

echo Build complete.
echo Output: release\build-artifacts\dist\MRS BLE Scanner.exe
endlocal
pause
