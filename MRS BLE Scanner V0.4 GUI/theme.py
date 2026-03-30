"""
theme.py — MRS BLE Scanner
Loads IBM Plex fonts from local files and applies the VS Code-inspired QSS theme.

Usage in app.py:
    from theme import apply_theme
    apply_theme(app)   # pass the QApplication instance, call BEFORE MainWindow()
"""

from pathlib import Path
from PySide6.QtGui import QFontDatabase, QFont
from PySide6.QtWidgets import QApplication


def _load_fonts(app_dir: Path) -> bool:
    """Register IBM Plex Sans and IBM Plex Mono from the fonts/ folder."""
    fonts_root = app_dir / "fonts"

    font_files = [
        # IBM Plex Sans — static weights
        fonts_root / "IBM_Plex_Sans" / "static" / "IBMPlexSans-Regular.ttf",
        fonts_root / "IBM_Plex_Sans" / "static" / "IBMPlexSans-Medium.ttf",
        fonts_root / "IBM_Plex_Sans" / "static" / "IBMPlexSans-SemiBold.ttf",
        fonts_root / "IBM_Plex_Sans" / "static" / "IBMPlexSans-Bold.ttf",
        fonts_root / "IBM_Plex_Sans" / "static" / "IBMPlexSans-Light.ttf",
        # IBM Plex Mono
        fonts_root / "IBM_Plex_Mono" / "IBMPlexMono-Regular.ttf",
        fonts_root / "IBM_Plex_Mono" / "IBMPlexMono-Medium.ttf",
        fonts_root / "IBM_Plex_Mono" / "IBMPlexMono-SemiBold.ttf",
        fonts_root / "IBM_Plex_Mono" / "IBMPlexMono-Bold.ttf",
        fonts_root / "IBM_Plex_Mono" / "IBMPlexMono-Light.ttf",
    ]

    loaded = 0
    for path in font_files:
        if path.exists():
            fid = QFontDatabase.addApplicationFont(str(path))
            if fid >= 0:
                loaded += 1
        else:
            print(f"[theme] Font not found: {path}")

    print(f"[theme] Loaded {loaded}/{len(font_files)} font files.")
    return loaded > 0


def _build_qss() -> str:
    return """
/* ── BASE ── */
QWidget {
    background-color: #ffffff;
    color: #1a1d21;
    font-family: "IBM Plex Sans";
    font-size: 13px;
    selection-background-color: #dafbe1;
    selection-color: #1a1d21;
}

/* ── TITLE BAR ── */
QFrame#titlebar {
    min-height: 36px;
    max-height: 36px;
    background: #ffffff;
    border-bottom: 1px solid #e1e4e8;
}
QLabel#titlebarLogo {
    min-width: 18px; max-width: 18px;
    min-height: 18px; max-height: 18px;
    background: transparent;
    border: none;
}
QLabel#titlebarTitle {
    color: #57606a;
    font-size: 12px;
    font-weight: 500;
}
QLabel#titlebarStatusDot {
    color: #1a7f37;
    font-size: 10px;
}
QLabel#titlebarStatus {
    color: #8c959f;
    font-family: "IBM Plex Mono";
    font-size: 11px;
}

/* macOS-style window buttons */
QPushButton#winClose,
QPushButton#winMin,
QPushButton#winMax {
    border: none;
    border-radius: 7px;
    font-size: 0px;
    min-width: 13px;  max-width: 13px;
    min-height: 13px; max-height: 13px;
    padding: 0;
    margin: 0 2px;
}
QPushButton#winClose  { background: #ff5f57; color: #ff5f57; }
QPushButton#winMin    { background: #ffbd2e; color: #ffbd2e; }
QPushButton#winMax    { background: #28ca42; color: #28ca42; }
QPushButton#winClose:hover  { background: #e0443c; }
QPushButton#winMin:hover    { background: #d9a011; }
QPushButton#winMax:hover    { background: #1fa832; }

/* ── TOOLBAR ── */
QFrame#toolbar {
    min-height: 48px;
    max-height: 48px;
    background: #f8f9fa;
    border-bottom: 1px solid #e1e4e8;
}

/* Toolbar buttons */
QPushButton#btnPrimary,
QPushButton#btnSecondary,
QPushButton#btnDanger,
QPushButton#btnGhost {
    font-family: "IBM Plex Sans";
    font-size: 12px;
    font-weight: 600;
    padding: 6px 14px;
    border-radius: 6px;
    min-height: 28px;
}
QPushButton#btnPrimary {
    background: #1a7f37;
    color: #ffffff;
    border: 1px solid #1a7f37;
}
QPushButton#btnPrimary:hover  { background: #166d30; border-color: #166d30; }
QPushButton#btnPrimary:pressed { background: #124f24; }
QPushButton#btnPrimary:disabled { background: #94d3a2; border-color: #94d3a2; color: rgba(255,255,255,0.6); }

QPushButton#btnSecondary {
    background: #ffffff;
    color: #1a1d21;
    border: 1px solid #d0d7de;
}
QPushButton#btnSecondary:hover   { background: #f0f2f5; }
QPushButton#btnSecondary:pressed { background: #e5e9ef; }
QPushButton#btnSecondary:disabled { color: #8c959f; border-color: #e1e4e8; }

QPushButton#btnDanger {
    background: transparent;
    color: #cf222e;
    border: 1px solid #d0d7de;
}
QPushButton#btnDanger:hover   { background: #fff0f0; border-color: #cf222e; }
QPushButton#btnDanger:pressed { background: #ffe0e0; }
QPushButton#btnDanger:disabled { color: #d9a0a4; border-color: #e1e4e8; }

QPushButton#btnGhost {
    background: transparent;
    color: #57606a;
    border: 1px solid transparent;
    font-size: 12px;
    font-weight: 500;
}
QPushButton#btnGhost:hover   { background: #f0f2f5; border-color: #e1e4e8; }
QPushButton#btnGhost:pressed { background: #e5e9ef; }
QPushButton#btnGhost:disabled { color: #8c959f; }

/* Toolbar divider */
QFrame#toolbarDivider {
    min-width: 1px; max-width: 1px;
    min-height: 22px; max-height: 22px;
    background: #d0d7de;
    margin: 0 4px;
}

/* Status badges in toolbar */
QLabel#badgeDisconnected,
QLabel#badgeSensor,
QLabel#badgeNB {
    border-radius: 12px;
    padding: 3px 10px;
    font-family: "IBM Plex Mono";
    font-size: 11px;
    font-weight: 500;
}
QLabel#badgeDisconnected {
    background: #f0f2f5;
    color: #8c959f;
    border: 1px solid #e1e4e8;
}
QLabel#badgeConnected {
    background: #dafbe1;
    color: #1a7f37;
    border: 1px solid #82d49a;
    border-radius: 12px;
    padding: 3px 10px;
    font-family: "IBM Plex Mono";
    font-size: 11px;
    font-weight: 500;
}
QLabel#badgeSensor {
    background: #eaf5ff;
    color: #0550ae;
    border: 1px solid #c8e1ff;
}
QLabel#badgeNB {
    background: #fff8c5;
    color: #9a6700;
    border: 1px solid #e8c84b;
}

/* ── SPLITTER ── */
QSplitter#body {
    background: #ffffff;
}
QSplitter::handle {
    background: #e1e4e8;
    width: 1px;
}
QSplitter::handle:hover {
    background: #1a7f37;
}

/* ── TAB WIDGET ── */
QTabWidget {
    border: none;
}
QTabWidget::pane {
    border: none;
    border-top: 1px solid #e1e4e8;
    background: #ffffff;
    top: -1px;
}
QTabBar {
    background: #f8f9fa;
    border-bottom: 1px solid #e1e4e8;
}
QTabBar::tab {
    background: #f8f9fa;
    border: none;
    border-right: 1px solid #e1e4e8;
    border-bottom: 2px solid transparent;
    padding: 8px 14px;
    color: #8c959f;
    font-family: "IBM Plex Sans";
    font-size: 12px;
    font-weight: 500;
    min-width: 80px;
}
QTabBar::tab:selected {
    background: #ffffff;
    color: #1a1d21;
    border-bottom: 2px solid #1a7f37;
}
QTabBar::tab:hover:!selected {
    background: #f0f2f5;
    color: #57606a;
}
QTabBar::tab:first {
    border-left: none;
}

/* Close button on tabs */
QTabBar::close-button {
    image: none;
    subcontrol-position: right;
}

/* ── PANE HEADERS ── */
QLabel#paneHeader {
    min-height: 34px;
    max-height: 34px;
    padding: 0px 16px;
    border-bottom: 1px solid #e1e4e8;
    color: #7a8694;
    font-family: "IBM Plex Sans";
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1.2px;
    background: #ffffff;
    qproperty-alignment: AlignVCenter;
}

/* ── TEXT AREAS ── */
QTextEdit#paneContent {
    border: none;
    border-radius: 0;
    padding: 12px 16px;
    background: #ffffff;
    color: #1a1d21;
    font-family: "IBM Plex Mono";
    font-size: 12px;
    line-height: 1.6;
    selection-background-color: #dafbe1;
}
QTextEdit#paneContent:focus {
    border: none;
    outline: none;
}
QTextEdit {
    border: 1px solid #d0d7de;
    border-radius: 6px;
    padding: 8px;
    background: #ffffff;
    color: #1a1d21;
    font-family: "IBM Plex Mono";
    font-size: 12px;
}

/* Scrollbars */
QScrollBar:vertical {
    background: transparent;
    width: 8px;
    margin: 0;
}
QScrollBar::handle:vertical {
    background: #d0d7de;
    border-radius: 4px;
    min-height: 20px;
}
QScrollBar::handle:vertical:hover { background: #8c959f; }
QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical { background: transparent; }

QScrollBar:horizontal {
    background: transparent;
    height: 8px;
    margin: 0;
}
QScrollBar::handle:horizontal {
    background: #d0d7de;
    border-radius: 4px;
    min-width: 20px;
}
QScrollBar::handle:horizontal:hover { background: #8c959f; }
QScrollBar::add-line:horizontal,
QScrollBar::sub-line:horizontal { width: 0; }

/* ── TERMINAL / TRANSMIT LOG ── */
QFrame#terminalBar {
    min-height: 42px;
    max-height: 42px;
    border-top: 1px solid #e1e4e8;
    background: #f8f9fa;
}
QLabel#prompt {
    color: #1a7f37;
    font-family: "IBM Plex Mono";
    font-size: 16px;
    font-weight: 700;
    padding: 0 2px;
}
QLineEdit#terminalInput {
    background: #ffffff;
    border: 1px solid #d0d7de;
    border-radius: 6px;
    color: #57606a;
    font-family: "IBM Plex Mono";
    font-size: 12px;
    padding: 5px 10px;
    min-height: 28px;
}
QLineEdit#terminalInput:focus {
    border-color: #0969da;
    background: #ffffff;
}
QLineEdit#terminalInput:disabled {
    background: #f8f9fa;
    color: #8c959f;
}
QPushButton#sendBtn {
    background: #0969da;
    color: #ffffff;
    border: none;
    border-radius: 6px;
    padding: 6px 14px;
    font-family: "IBM Plex Sans";
    font-size: 12px;
    font-weight: 600;
    min-height: 28px;
}
QPushButton#sendBtn:hover   { background: #0758c0; }
QPushButton#sendBtn:pressed { background: #0548a8; }
QPushButton#sendBtn:disabled { background: #8ab8f0; }

/* ── RIGHT PANEL SECTIONS ── */
QFrame#section {
    background: #ffffff;
    border: none;
}
QLabel#sectionHeader {
    min-height: 34px;
    max-height: 34px;
    padding: 0px 14px;
    color: #7a8694;
    font-family: "IBM Plex Sans";
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1.3px;
    background: #f8f9fa;
    border-bottom: 1px solid #e1e4e8;
    border-top: 1px solid #e1e4e8;
    qproperty-alignment: AlignVCenter;
}

/* ── LIST WIDGET ── */
QListWidget#sectionBody {
    border: none;
    border-radius: 0;
    background: #ffffff;
    color: #1a1d21;
    font-family: "IBM Plex Sans";
    font-size: 12px;
    outline: none;
}
QListWidget#sectionBody::item {
    padding: 8px 14px;
    border-bottom: 1px solid #f0f2f5;
}
QListWidget#sectionBody::item:selected {
    background: #dafbe1;
    color: #1a7f37;
}
QListWidget#sectionBody::item:hover:!selected {
    background: #f8f9fa;
}
QListWidget {
    border: 1px solid #e1e4e8;
    border-radius: 6px;
    background: #ffffff;
    outline: none;
}

/* ── COMMAND CONSOLE BUTTONS ── */
QPushButton#cmdBtn {
    background: #ffffff;
    border: 1px solid #d0d7de;
    border-radius: 6px;
    padding: 5px 10px;
    font-family: "IBM Plex Mono";
    font-size: 11px;
    font-weight: 500;
    color: #1a1d21;
    min-height: 26px;
}
QPushButton#cmdBtn:hover   { background: #f0f2f5; border-color: #8c959f; }
QPushButton#cmdBtn:pressed { background: #e5e9ef; }
QPushButton#cmdBtn:disabled { color: #8c959f; border-color: #e1e4e8; }

QPushButton#generateBtn {
    background: #dafbe1;
    color: #1a7f37;
    border: 1px solid #82d49a;
    border-radius: 6px;
    padding: 5px 12px;
    font-family: "IBM Plex Sans";
    font-size: 11px;
    font-weight: 600;
    min-height: 26px;
}
QPushButton#generateBtn:hover   { background: #c8f2d4; border-color: #1a7f37; }
QPushButton#generateBtn:pressed { background: #aeebc0; }
QPushButton#generateBtn:disabled { background: #f0f2f5; color: #8c959f; border-color: #e1e4e8; }

/* ── COMBO BOX ── */
QComboBox {
    background: #ffffff;
    border: 1px solid #d0d7de;
    border-radius: 6px;
    padding: 4px 10px;
    font-family: "IBM Plex Sans";
    font-size: 11px;
    color: #1a1d21;
    min-height: 26px;
    min-width: 130px;
}
QComboBox:hover { border-color: #8c959f; }
QComboBox:focus { border-color: #0969da; }
QComboBox::drop-down {
    border: none;
    width: 20px;
}
QComboBox::down-arrow {
    width: 10px;
    height: 10px;
}
QComboBox QAbstractItemView {
    border: 1px solid #d0d7de;
    border-radius: 6px;
    background: #ffffff;
    selection-background-color: #dafbe1;
    selection-color: #1a1d21;
    padding: 4px;
    font-size: 11px;
}

/* ── LINE EDIT (generic) ── */
QLineEdit {
    background: #ffffff;
    border: 1px solid #d0d7de;
    border-radius: 6px;
    padding: 5px 10px;
    color: #1a1d21;
    font-family: "IBM Plex Sans";
    font-size: 12px;
    min-height: 28px;
}
QLineEdit:focus { border-color: #0969da; }
QLineEdit:disabled { background: #f8f9fa; color: #8c959f; }

/* ── STATUS BAR ── */
QFrame#statusbar {
    min-height: 26px;
    max-height: 26px;
    background: #176f31;
    border-top: 1px solid #0f5f28;
}
QLabel#statusItem,
QLabel#statusItemStrong {
    color: #eefbf2;
    font-family: "IBM Plex Mono";
    font-size: 11px;
    background: transparent;
}
QLabel#statusItemStrong {
    font-weight: 700;
    color: #ffffff;
}

/* ── MESSAGE BOX ── */
QMessageBox {
    background: #ffffff;
    font-family: "IBM Plex Sans";
    font-size: 13px;
}
QMessageBox QPushButton {
    background: #ffffff;
    border: 1px solid #d0d7de;
    border-radius: 6px;
    padding: 6px 16px;
    font-size: 12px;
    font-weight: 500;
    min-width: 80px;
}
QMessageBox QPushButton:hover { background: #f0f2f5; }
QMessageBox QPushButton:default {
    background: #1a7f37;
    color: #ffffff;
    border-color: #1a7f37;
}
QMessageBox QPushButton:default:hover { background: #166d30; }

/* ── TOOLTIP ── */
QToolTip {
    background: #1a1d21;
    color: #ffffff;
    border: none;
    border-radius: 4px;
    padding: 4px 8px;
    font-family: "IBM Plex Sans";
    font-size: 11px;
}
"""


def apply_theme(app: QApplication) -> None:
    """
    Call this ONCE, passing the QApplication instance, before creating any windows.
    It loads fonts and applies the full QSS theme.
    """
    app_dir = Path(__file__).resolve().parent
    _load_fonts(app_dir)

    # Set IBM Plex Sans as the application default font
    default_font = QFont("IBM Plex Sans", 13)
    default_font.setWeight(QFont.Weight.Normal)
    app.setFont(default_font)

    app.setStyleSheet(_build_qss())
