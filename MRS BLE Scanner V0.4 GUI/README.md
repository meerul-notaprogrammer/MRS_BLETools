# MRS BLE Scanner V0.4 GUI

Advanced BLE scanner with a full GUI frontend for Windows field engineers.

## Stack

- **Frontend**: Standalone HTML/CSS/JS (`mrs_ble_scanner.html`) — dark theme, Geist fonts
- **Backend**: Python (`app.py`) — Flask-based bridge between BLE and the frontend
- **BLE Engine**: `ble_backend.py` — bleak-based BLE scanning and GATT communication
- **Diagnostics**: `NetworkDiagnostics.py` — NB-IoT layer analysis
- **Reports**: `PDFReportGenerator.py` — Auto PDF generation after TEST_PACKET
- **Theme**: `theme.py` — UI theming system
- **Launcher**: `launcher.py` — App entry point

## What's New in V0.4

- Full GUI redesign: dark theme, GitHub-dark palette, Geist/Geist Mono fonts
- Windows-style window controls (min/max/close) in top-right
- Removed "Ready" pill from titlebar — status lives in the green statusbar
- Generate Report button: auto-sends `GENERATE_REPORT` directly (no manual input)
- Quick Command buttons: auto-send on click, logged as [TX] immediately
- Plugin system for custom commands (add/delete, color-coded, persisted in localStorage)
- Resizable terminal panel (drag the divider)
- Collapsible right-panel sections
- Tab system with dynamic tabs + Settings tab

## Running

```
RUN_TEST.bat
```

or

```
pip install -r requirements.txt
python launcher.py
```

## Key Files

| File | Role |
|---|---|
| `mrs_ble_scanner.html` | Frontend GUI (open in Tauri webview or browser) |
| `app.py` | Flask backend |
| `ble_backend.py` | BLE scan + GATT engine |
| `NetworkDiagnostics.py` | NB-IoT diagnostics engine |
| `PDFReportGenerator.py` | PDF report generator |
| `theme.py` | UI theme |
| `command_intelligence.py` | Command catalog |
| `quick_commands.json` | Saved quick commands |
| `requirements.txt` | Python dependencies |

## Version

- Version: 0.4.0
- Redesign applied: 2026-03-30
