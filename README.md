# MRS BLE Scanner Suite

A suite of Bluetooth Low Energy diagnostic tools designed for field engineers to connect, debug, and generate reports from MRS NB-IoT sensors.

## Version History

### V0.1 & V0.2 (Legacy)
- Built using basic command-line scripts and early Tkinter/PySide interfaces.
- Implemented core BLE connectivity using `bleak`.
- Introduced auto-generation of diagnostic PDF reports with `reportlab`.
- Relied heavily on raw AT command parsing and regex extraction.

### V0.3
- Attempted initial GUI enhancements but encountered stability and scaling issues.
- Transitioned toward modularizing the BLE backend separately from the UI.

### V0.4 GUI (Current Release)
The most significant update, fully modernizing the architecture into a self-contained web-based desktop application.

**Key V0.4 Updates:**
- **Web-based UI UI**: Migrated from PySide6 widgets to a `QWebEngineView` hosting a modern HTML/CSS/JS frontend.
- **Aesthetics**: Complete dark-theme redesign using GitHub-dark palette and Geist fonts. Included a light-theme toggle.
- **Native OS Feel**: Frameless window design with custom edge detection that hooks directly into the Windows OS (`startSystemResize`/`startSystemMove`) for perfect snapping and resizing.
- **Standalone Executable**: Successfully packaged the entire Python backend, Chromium engine, and assets into a single `--onefile` executable payload (`.exe`) via PyInstaller.
- **Persistent Data**: Reports and user settings (`quick_commands.json`) confidently deploy directly next to the running `.exe`, preventing data loss when the temporary `_MEIPASS` bundle wipes.

## Known Bugs in V0.4
- The `autoScan` setting state occasionally un-syncs visually from the persistent `localStorage` when rapidly toggling the theme.
- The `startSystemResize` edges visually overlap with the Chromium layout scrollbars slightly, making the extreme right scrollbar tricky to click natively without triggering a window resize cursor.

## Future Improvements
- **Migrate to Tauri**: Completely replace the heavy PySide6/QWebEngine (which results in a 230MB executable) with a lightweight Rust+Tauri backend interacting with `btleplug`. This will reduce the executable size to ~10MB and vastly improve startup time.
- **Plugin System**: Build out the currently hidden plugin manager so engineers can seamlessly map custom AT command sequences via an external JSON file configuration.
- **Cross-Platform**: Compile macOS `dmg` and Linux `AppImage` distributions for engineers using alternative operating systems.
