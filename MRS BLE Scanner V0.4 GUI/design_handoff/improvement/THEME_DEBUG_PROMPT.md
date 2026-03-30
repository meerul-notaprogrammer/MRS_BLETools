# MRS BLE Scanner — Theme Debug & QA Prompt

Use this prompt with Codex after applying `theme.py` and the updated `app.py`.
Run the app first, take a screenshot, then give Codex this prompt along with the screenshot.

---

## Context

I applied a new `theme.py` and updated `app.py` to style my PySide6 desktop app
(MRS BLE Scanner) to look like a VS Code-inspired design — white background,
IBM Plex Sans + IBM Plex Mono fonts, green accents, clean panels.

The theme is applied via `apply_theme(app)` in `main()` before any window is created.
Fonts are loaded from a local `fonts/` folder using `QFontDatabase.addApplicationFont()`.

Below are the things to check and fix. Work through them one by one.

---

## 1. FONT CHECK (Most Important)

**What to verify:**
- The console should print `[theme] Loaded 10/10 font files.` on startup
- If it prints less than 10, the font paths in `theme.py` `_load_fonts()` are wrong

**How to fix if fonts are missing:**
Check that the `fonts/` folder exists next to `app.py` with this exact structure:
```
fonts/
  IBM_Plex_Sans/
    static/
      IBMPlexSans-Regular.ttf
      IBMPlexSans-Medium.ttf
      IBMPlexSans-SemiBold.ttf
      IBMPlexSans-Bold.ttf
      IBMPlexSans-Light.ttf
  IBM_Plex_Mono/
    IBMPlexMono-Regular.ttf
    IBMPlexMono-Medium.ttf
    IBMPlexMono-SemiBold.ttf
    IBMPlexMono-Bold.ttf
    IBMPlexMono-Light.ttf
```
If paths differ, update the `font_files` list in `theme.py` `_load_fonts()` to match.

**Visual check:**
- UI text should look clean and modern (IBM Plex Sans) — NOT chunky system font
- Log output areas should use a monospace font (IBM Plex Mono)
- If it still looks like default Windows font, fonts failed to load — fix paths first

---

## 2. TITLE BAR

**What it should look like:**
- Thin bar, white background, 36px tall
- MRS logo icon (18x18) on the left
- "MRS BLE Scanner — v0.4.0" in grey next to it
- Green dot + "Status: Ready" in monospace on the right
- Three colored circle buttons: red, yellow, green (macOS style) far right
- No text inside the circle buttons — just solid colored circles

**Common problems and fixes:**

| Problem | Fix |
|---|---|
| Buttons show "●" text instead of colored circles | In `theme.py`, set `font-size: 0px` on `#winClose`, `#winMin`, `#winMax` and give them a solid `background` color with `border-radius: 7px` |
| Buttons are too big or misaligned | Set `min-width/max-width/min-height/max-height: 13px` and `padding: 0` |
| Logo not showing | Check `self.logo_path` — make sure `MRS-Logo.png` exists in the same folder as `app.py` |
| Title bar too tall | Confirm `min-height: 36px; max-height: 36px` on `QFrame#titlebar` in QSS |

---

## 3. TOOLBAR

**What it should look like:**
- Light grey background (`#f8f9fa`), 48px tall, bottom border
- Three buttons: `Start Scan` (green filled), `Connect` (white outline), `Disconnect` (red text, white outline)
- Thin vertical divider line between buttons and badges
- Three pill-shaped badges: grey "● Disconnected", blue "Sensor Type: Unknown", yellow "NB_SHOW: OFF"
- `Settings` button on the far right (ghost style — no background, just text)

**Common problems and fixes:**

| Problem | Fix |
|---|---|
| Buttons look flat/unstyled | Make sure `objectName` is set correctly: `btnPrimary`, `btnSecondary`, `btnDanger`, `btnGhost` |
| Badges have no background/border | Check `objectName` on QLabels: `badgeDisconnected`, `badgeSensor`, `badgeNB` |
| Toolbar too short/tall | Set `min-height: 48px; max-height: 48px` on `QFrame#toolbar` |
| Divider not visible | Check `QFrame#toolbarDivider` has `min-width: 1px; max-width: 1px; background: #d0d7de` |
| Buttons disabled look wrong | Add `:disabled` state in QSS for each button type |

---

## 4. TAB BAR

**What it should look like:**
- Light grey tab bar background
- Inactive tabs: grey text, no underline
- Active tab: dark text, 2px green bottom border, white background
- "Sensor Stream" tab has NO close button (X)
- All other tabs DO have a close button (X)
- Tab bar should scroll horizontally if many tabs are open

**Common problems and fixes:**

| Problem | Fix |
|---|---|
| Active tab has no green underline | Add `border-bottom: 2px solid #1a7f37` to `QTabBar::tab:selected` in QSS |
| Sensor Stream tab shows a close button | Confirm this line exists in `_build_ui()`: `self.viewer_tabs.tabBar().setTabButton(0, QTabBar.ButtonPosition.RightSide, None)` |
| All tabs show close buttons including Sensor Stream | Move that line AFTER `self.viewer_tabs.addTab(sensor_tab, ...)` |
| Tab pane has an ugly border | Set `QTabWidget::pane { border: none; border-top: 1px solid #e1e4e8; }` |
| Tab bar background is white not grey | Add `QTabBar { background: #f8f9fa; }` to QSS |

---

## 5. SENSOR DATA STREAM PANE

**What it should look like:**
- "SENSOR DATA STREAM" header — small caps label, grey text, light border bottom
- Large text area below — white background, IBM Plex Mono, 12px
- Color-coded lines: errors red, success green, AT+ commands blue, TEST_PACKET orange, normal dark

**Common problems and fixes:**

| Problem | Fix |
|---|---|
| Header label too tall or has wrong padding | Check `QLabel#paneHeader` — set `min-height: 34px; max-height: 34px; padding: 0px 16px` |
| Text area has a border/rounded corners | Set `QTextEdit#paneContent { border: none; border-radius: 0; }` |
| Font in text area is wrong | The `setFont()` calls were removed from `_build_ui()` — font is now set via QSS on `#paneContent`. If still wrong, add back `self.rx_text.setFont(QFont("IBM Plex Mono", 12))` |
| Colored text not showing | Check `_append_rx_line()` — it uses inline HTML spans. Make sure `QTextEdit` is not in plain text mode |

---

## 6. TRANSMIT LOG + TERMINAL BAR

**What it should look like:**
- "TRANSMIT LOG" header (same style as pane header)
- Scrollable log area, max 160px tall, IBM Plex Mono
- Terminal bar at the bottom: light grey, 42px tall, top border
- `›` prompt in green on the left
- Text input (white, rounded, border) filling remaining width
- `Send` button (blue filled) on the right

**Common problems and fixes:**

| Problem | Fix |
|---|---|
| Terminal bar too tall/short | Set `min-height: 42px; max-height: 42px` on `QFrame#terminalBar` |
| Send button is grey/unstyled | Confirm `objectName` is `sendBtn` and QSS has `QPushButton#sendBtn` rules |
| Input box has no border | Check `QLineEdit#terminalInput` has `border: 1px solid #d0d7de; border-radius: 6px` |
| Prompt `›` is not green | Check `QLabel#prompt` has `color: #1a7f37` and `font-family: "IBM Plex Mono"` |
| Input/Send disabled when disconnected | This is correct behavior — `send_btn.setEnabled(False)` in `_set_disconnected_state()` |

---

## 7. RIGHT PANEL

**What it should look like:**
- Three stacked sections: NHR Device Queue, Command Console, Reports
- Each section has a grey header label in small caps with a bottom border
- Device Queue: scrollable list of BLE devices
- Command Console: row of buttons — `EasyTest`, `TEST_PACKET`, `NB_SHOW` (outlined), `Generate Report` (green filled)
- Reports: sort dropdown + Refresh button, then scrollable list of report files

**Common problems and fixes:**

| Problem | Fix |
|---|---|
| Section headers have no background | Check `QLabel#sectionHeader` has `background: #f8f9fa` |
| Command buttons unstyled | Confirm `objectName` is `cmdBtn` for the three command buttons and `generateBtn` for Generate Report |
| Generate Report button wrong color | Check `QPushButton#generateBtn` has `background: #dafbe1; color: #1a7f37; border: 1px solid #82d49a` |
| List items have no padding | Check `QListWidget#sectionBody::item { padding: 8px 14px; }` |
| Combo box unstyled | Check `QComboBox` rules exist in QSS — no objectName needed, targets all QComboBox |
| Right panel too wide/narrow | Adjust `splitter.setSizes([1060, 500])` — first number is left panel, second is right |

---

## 8. STATUS BAR (Bottom)

**What it should look like:**
- Dark green bar, 28px tall, full width
- White text: "● MRS BLE Scanner" (bold) | "v0.4.0" | "● Disconnected" on left
- Time (e.g. "04:10:40 PM") on the right in bold monospace

**Common problems and fixes:**

| Problem | Fix |
|---|---|
| Status bar is white not green | Check `QFrame#statusbar` has `background: #1a7f37` |
| Text is dark/invisible | Check `QLabel#statusItem` and `QLabel#statusItemStrong` have `color: rgba(255,255,255,0.9)` |
| Time not updating | Check `self.clock_timer` is started in `_init_timers()` and `_update_clock()` is connected |
| Status bar too tall | Set `min-height: 28px; max-height: 28px` on `QFrame#statusbar` |

---

## 9. CONNECTED STATE VISUAL CHANGES

When a device connects, these things should change visually:

| Element | Disconnected | Connected |
|---|---|---|
| Connection badge | Grey "● Disconnected" | Green "● Connected" |
| Send button | Disabled (grey) | Enabled (blue) |
| Command input | Disabled (grey bg) | Enabled (white bg) |
| Generate Report btn | Disabled | Enabled |
| Status bar right text | "● Disconnected" | "● Connected (SensorType)" |

**How to verify the badge color change works:**
The `on_connected()` method switches `objectName` from `badgeDisconnected` to `badgeConnected`
and calls `style().unpolish()` / `style().polish()` to force Qt to re-read the QSS.
If the badge doesn't turn green on connect, add this check:
```python
# In on_connected(), after setting objectName:
self.connection_label.style().unpolish(self.connection_label)
self.connection_label.style().polish(self.connection_label)
self.connection_label.update()
```

---

## 10. GENERAL QSS ISSUES IN PYSIDE6/QT ON WINDOWS

These are known Qt quirks that may require fixes regardless of QSS content:

| Issue | Fix |
|---|---|
| `font-family: "IBM Plex Sans"` not applying | Try without quotes: `font-family: IBM Plex Sans` in QSS |
| Scrollbars still look like Windows default | Add `-webkit-` prefix is NOT needed in Qt — but make sure no `QScrollBar` rules conflict |
| `border-radius` on buttons not showing | Some Windows Qt builds ignore border-radius unless `background` is explicitly set |
| QSS not applying to child widgets | Change `QWidget { ... }` to be first rule so it cascades properly |
| Tab bar height looks off | Qt tab bar ignores `height` — use `padding` to control tab height instead |
| Combo box dropdown arrow missing | Qt uses system arrow by default — provide a custom `::down-arrow` image or leave it |

---

## QUICK CHECKLIST BEFORE REPORTING A BUG

Before saying something is broken, verify:

- [ ] `[theme] Loaded 10/10 font files.` printed in console
- [ ] `theme.py` is in the same folder as `app.py`
- [ ] `fonts/` folder is in the same folder as `app.py`
- [ ] `apply_theme(app)` is called in `main()` BEFORE `MainWindow()` is created
- [ ] `self._apply_theme()` call is fully removed from `MainWindow.__init__()`
- [ ] The old `_apply_theme()` method is fully deleted from the class
- [ ] You are running via `RUN_TEST.bat`, not an old `.exe` from `release/`

---

## HOW TO GIVE CODEX A GOOD BUG REPORT

When something looks wrong, tell Codex:

1. **Which element** — e.g. "the Connect button", "the tab bar", "the status bar"
2. **What it looks like** — e.g. "white background, no border, wrong font size"
3. **What it should look like** — e.g. "white background, 1px grey border, rounded corners, IBM Plex Sans 12px"
4. **Attach a screenshot** — always include one, it saves 10 messages of back and forth
5. **Paste the relevant QSS block** from `theme.py` if you think it's a QSS issue

The more specific you are, the faster it gets fixed.
