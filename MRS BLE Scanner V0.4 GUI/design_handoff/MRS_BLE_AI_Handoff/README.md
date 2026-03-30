# MRS BLE Scanner V0.4 GUI

## Run for testing
- Double-click `RUN_TEST.bat`

This runs the latest source code directly.

## Build EXE and installer
- EXE only: run `release\installer\build.bat`
- EXE + Setup installer: run `release\installer\Build_Installer.bat`

Both scripts now auto-generate `assets\logo\MRS-Logo.ico` from `MRS-Logo.png` and apply it to the EXE/installer.

## Where things are
- Product code: `app.py`, `ble_backend.py`, `command_intelligence.py`
- Assets: `assets/logo/`
- Installer/release scripts: `release/installer/`
- Old built outputs: `release/build-artifacts/`
