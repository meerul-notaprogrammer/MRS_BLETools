import html
import re
import sys
from datetime import datetime
from pathlib import Path
from functools import partial

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTabBar,
    QTabWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ble_backend import BleBackend
from command_intelligence import default_bundle_command, split_bundle
from NetworkDiagnostics import NetworkDiagnostics
from PDFReportGenerator import PDFReportGenerator

try:
    from PySide6.QtPdf import QPdfDocument
    from PySide6.QtPdfWidgets import QPdfView

    PDF_EMBED_AVAILABLE = True
except Exception:
    PDF_EMBED_AVAILABLE = False


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.app_dir = Path(__file__).resolve().parent
        self.logo_path = self.app_dir / "MRS-Logo.png"
        self.setWindowTitle("MRS BLE Scanner V0.4")
        self.resize(1560, 920)
        if self.logo_path.exists():
            self.setWindowIcon(QIcon(str(self.logo_path)))

        self.backend = BleBackend()

        self.device_cache = []
        self.connected = False
        self.live_scanning = False
        self.scan_dot_count = 0
        self.nb_show_on = False

        self.current_device_name = ""
        self.current_sensor_label = "Unknown"
        self.current_device_imei = "000000000000000"

        self.reports_root = Path(__file__).resolve().parent / "reports"
        self.reports_root.mkdir(parents=True, exist_ok=True)
        self.current_report_dir = None

        self.diagnostics = NetworkDiagnostics()
        self.pdf_generator = PDFReportGenerator()

        self.report_pending = False
        self.report_end_markers = [
            "AT+CIPCLOSE",
            "AT+NETCLOSE",
            "+QCSLEEP: HIB2",
            "QCSLEEP=0",
            "AT+CFUN=0",
            "AT+CFUN=4",
        ]

        self._build_ui()
        self._apply_theme()
        self._wire_signals()
        self._init_timers()
        self._set_disconnected_state()

    def _build_ui(self):
        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # TITLE BAR (visual style)
        titlebar = QFrame()
        titlebar.setObjectName("titlebar")
        title_layout = QHBoxLayout(titlebar)
        title_layout.setContentsMargins(16, 0, 16, 0)
        title_layout.setSpacing(10)

        logo = QLabel("")
        logo.setObjectName("titlebarLogo")
        if self.logo_path.exists():
            pix = QPixmap(str(self.logo_path))
            if not pix.isNull():
                logo.setPixmap(
                    pix.scaled(18, 18, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                )
                logo.setAlignment(Qt.AlignCenter)
        else:
            logo.setText("⚛")
        title_layout.addWidget(logo)

        self.title_label = QLabel("MRS BLE Scanner — v0.4.0")
        self.title_label.setObjectName("titlebarTitle")
        title_layout.addWidget(self.title_label)

        title_layout.addStretch(1)

        self.status_dot = QLabel("●")
        self.status_dot.setObjectName("titlebarStatusDot")
        title_layout.addWidget(self.status_dot)
        self.status_label = QLabel("Status: Ready")
        self.status_label.setObjectName("titlebarStatus")
        title_layout.addWidget(self.status_label)

        self.win_close = QPushButton("●")
        self.win_min = QPushButton("●")
        self.win_max = QPushButton("●")
        self.win_close.setObjectName("winClose")
        self.win_min.setObjectName("winMin")
        self.win_max.setObjectName("winMax")
        for btn, tip in (
            (self.win_close, "Close"),
            (self.win_min, "Minimize"),
            (self.win_max, "Maximize / Restore"),
        ):
            btn.setToolTip(tip)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setFlat(True)
            btn.setFocusPolicy(Qt.NoFocus)
            title_layout.addWidget(btn)
        outer.addWidget(titlebar)

        # TOOLBAR
        toolbar = QFrame()
        toolbar.setObjectName("toolbar")
        bar = QHBoxLayout(toolbar)
        bar.setContentsMargins(16, 0, 16, 0)
        bar.setSpacing(8)

        self.scan_btn = QPushButton("Start Scan")
        self.scan_btn.setObjectName("btnPrimary")
        self.connect_btn = QPushButton("Connect")
        self.connect_btn.setObjectName("btnSecondary")
        self.disconnect_btn = QPushButton("Disconnect")
        self.disconnect_btn.setObjectName("btnDanger")

        bar.addWidget(self.scan_btn)
        bar.addWidget(self.connect_btn)
        bar.addWidget(self.disconnect_btn)

        divider = QFrame()
        divider.setObjectName("toolbarDivider")
        bar.addWidget(divider)

        self.connection_label = QLabel("● Disconnected")
        self.connection_label.setObjectName("badgeDisconnected")
        self.sensor_label = QLabel("Sensor Type: Unknown")
        self.sensor_label.setObjectName("badgeSensor")
        self.nbshow_label = QLabel("NB_SHOW: OFF")
        self.nbshow_label.setObjectName("badgeNB")
        bar.addWidget(self.connection_label)
        bar.addWidget(self.sensor_label)
        bar.addWidget(self.nbshow_label)

        bar.addStretch(1)
        self.settings_btn = QPushButton("Settings")
        self.settings_btn.setObjectName("btnGhost")
        self.settings_btn.setEnabled(False)
        bar.addWidget(self.settings_btn)
        outer.addWidget(toolbar)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setObjectName("body")
        outer.addWidget(splitter, 1)

        # LEFT PANE
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.setSpacing(0)

        self.viewer_tabs = QTabWidget()
        self.viewer_tabs.setTabsClosable(True)
        self.viewer_tabs.tabCloseRequested.connect(self.on_tab_close_requested)

        sensor_tab = QWidget()
        sensor_layout = QVBoxLayout(sensor_tab)
        sensor_layout.setContentsMargins(0, 0, 0, 0)
        sensor_layout.setSpacing(0)

        rx_title = QLabel("SENSOR DATA STREAM")
        rx_title.setObjectName("paneHeader")
        sensor_layout.addWidget(rx_title)

        self.rx_text = QTextEdit()
        self.rx_text.setReadOnly(True)
        self.rx_text.setLineWrapMode(QTextEdit.NoWrap)
        self.rx_text.setFont(QFont("IBM Plex Mono", 11))
        self.rx_text.setObjectName("paneContent")
        sensor_layout.addWidget(self.rx_text, 1)

        tx_title = QLabel("TRANSMIT LOG")
        tx_title.setObjectName("paneHeader")
        sensor_layout.addWidget(tx_title)

        self.tx_text = QTextEdit()
        self.tx_text.setReadOnly(True)
        self.tx_text.setMaximumHeight(160)
        self.tx_text.setLineWrapMode(QTextEdit.NoWrap)
        self.tx_text.setFont(QFont("IBM Plex Mono", 10))
        self.tx_text.setObjectName("paneContent")
        sensor_layout.addWidget(self.tx_text)

        terminal_bar = QFrame()
        terminal_bar.setObjectName("terminalBar")
        terminal_layout = QHBoxLayout(terminal_bar)
        terminal_layout.setContentsMargins(8, 6, 8, 6)
        terminal_layout.setSpacing(8)

        prompt = QLabel("›")
        prompt.setObjectName("prompt")
        terminal_layout.addWidget(prompt)

        self.command_input = QLineEdit()
        self.command_input.setPlaceholderText("Type command or bundle: NB_SHOW+TEST_PACKET")
        self.command_input.setObjectName("terminalInput")
        self.send_btn = QPushButton("Send")
        self.send_btn.setObjectName("sendBtn")
        terminal_layout.addWidget(self.command_input, 1)
        terminal_layout.addWidget(self.send_btn)
        sensor_layout.addWidget(terminal_bar)

        self.viewer_tabs.addTab(sensor_tab, "▭  Sensor Stream")
        self.viewer_tabs.tabBar().setTabButton(0, QTabBar.ButtonPosition.RightSide, None)
        left_layout.addWidget(self.viewer_tabs)

        # RIGHT PANE
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)

        device_card = QFrame()
        device_card.setObjectName("section")
        device_layout = QVBoxLayout(device_card)
        device_layout.setContentsMargins(0, 0, 0, 0)
        device_layout.setSpacing(0)
        device_header = QLabel("NHR DEVICE QUEUE")
        device_header.setObjectName("sectionHeader")
        device_layout.addWidget(device_header)

        self.device_list = QListWidget()
        self.device_list.setObjectName("sectionBody")
        device_layout.addWidget(self.device_list, 1)
        right_layout.addWidget(device_card, 1)

        command_card = QFrame()
        command_card.setObjectName("section")
        command_layout = QVBoxLayout(command_card)
        command_layout.setContentsMargins(0, 0, 0, 0)
        command_layout.setSpacing(0)
        cmd_header = QLabel("COMMAND CONSOLE")
        cmd_header.setObjectName("sectionHeader")
        command_layout.addWidget(cmd_header)

        cmd_body = QWidget()
        cmd_body_layout = QVBoxLayout(cmd_body)
        cmd_body_layout.setContentsMargins(8, 8, 8, 8)
        cmd_body_layout.setSpacing(8)

        quick_row = QHBoxLayout()
        self.easy_btn = QPushButton("EasyTest")
        self.easy_btn.setObjectName("cmdBtn")
        self.test_btn = QPushButton("TEST_PACKET")
        self.test_btn.setObjectName("cmdBtn")
        self.nbshow_btn = QPushButton("NB_SHOW")
        self.nbshow_btn.setObjectName("cmdBtn")
        self.generate_report_btn = QPushButton("Generate Report")
        self.generate_report_btn.setObjectName("generateBtn")
        for btn in [self.easy_btn, self.test_btn, self.nbshow_btn, self.generate_report_btn]:
            quick_row.addWidget(btn)
        cmd_body_layout.addLayout(quick_row)

        command_layout.addWidget(cmd_body)
        right_layout.addWidget(command_card)

        report_card = QFrame()
        report_card.setObjectName("section")
        report_layout = QVBoxLayout(report_card)
        report_layout.setContentsMargins(0, 0, 0, 0)
        report_layout.setSpacing(0)

        report_header_wrap = QWidget()
        report_header = QHBoxLayout(report_header_wrap)
        report_header.setContentsMargins(8, 8, 8, 8)
        report_header.setSpacing(8)
        report_header.addStretch(1)
        self.sort_combo = QComboBox()
        self.sort_combo.addItems(["Newest first", "Oldest first"])
        self.refresh_reports_btn = QPushButton("Refresh")
        self.refresh_reports_btn.setObjectName("cmdBtn")
        report_header.addWidget(self.sort_combo)
        report_header.addWidget(self.refresh_reports_btn)
        top_label = QLabel("REPORTS")
        top_label.setObjectName("sectionHeader")
        report_layout.addWidget(top_label)
        report_layout.addWidget(report_header_wrap)

        self.report_list = QListWidget()
        self.report_list.setObjectName("sectionBody")
        report_layout.addWidget(self.report_list, 1)

        right_layout.addWidget(report_card, 1)

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([1060, 500])

        # Bottom status bar
        statusbar = QFrame()
        statusbar.setObjectName("statusbar")
        sb = QHBoxLayout(statusbar)
        sb.setContentsMargins(10, 0, 10, 0)
        sb.setSpacing(14)
        self.sb_app = QLabel("• MRS BLE Scanner")
        self.sb_ver = QLabel("v0.4.0")
        self.sb_status = QLabel("• Disconnected")
        self.sb_time = QLabel("")
        self.sb_app.setObjectName("statusItemStrong")
        self.sb_ver.setObjectName("statusItem")
        self.sb_status.setObjectName("statusItem")
        self.sb_time.setObjectName("statusItemStrong")
        sb.addWidget(self.sb_app)
        sb.addWidget(self.sb_ver)
        sb.addWidget(self.sb_status)
        sb.addStretch(1)
        sb.addWidget(self.sb_time)
        outer.addWidget(statusbar)

    def _apply_theme(self):
        self.setStyleSheet(
            """
            QWidget {
                background-color: #ffffff;
                color: #1a1d21;
                font-family: 'IBM Plex Sans', 'Segoe UI';
                font-size: 13px;
            }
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
                qproperty-alignment: AlignCenter;
            }
            QLabel#titlebarTitle { color: #57606a; font-size: 12px; font-weight: 500; }
            QLabel#titlebarStatusDot { color: #9bc6a7; font-size: 12px; }
            QLabel#titlebarStatus { color: #8c959f; font-family: 'IBM Plex Mono'; font-size: 11px; }
            QPushButton#winClose, QPushButton#winMin, QPushButton#winMax {
                border: none;
                background: transparent;
                font-size: 12px;
                min-width: 14px; max-width: 14px;
                min-height: 14px; max-height: 14px;
                padding: 0;
            }
            QPushButton#winClose { color: #ff5f57; }
            QPushButton#winMin { color: #ffbd2e; }
            QPushButton#winMax { color: #28ca42; }
            QPushButton#winClose:hover, QPushButton#winMin:hover, QPushButton#winMax:hover {
                opacity: 0.85;
            }

            QFrame#toolbar {
                min-height: 44px;
                max-height: 44px;
                background: #f8f9fa;
                border-bottom: 1px solid #e1e4e8;
            }
            QPushButton#btnPrimary, QPushButton#btnSecondary, QPushButton#btnDanger, QPushButton#btnGhost {
                font-size: 12px;
                font-weight: 600;
                padding: 6px 12px;
                border-radius: 6px;
            }
            QPushButton#btnPrimary {
                background: #1a7f37; color: white; border: 1px solid #1a7f37;
            }
            QPushButton#btnPrimary:hover { background: #166d30; border-color: #166d30; }
            QPushButton#btnSecondary { background: #ffffff; color: #1a1d21; border: 1px solid #d0d7de; }
            QPushButton#btnSecondary:hover { background: #f0f2f5; }
            QPushButton#btnDanger { background: transparent; color: #cf222e; border: 1px solid #d0d7de; }
            QPushButton#btnDanger:hover { background: #fff0f0; border-color: #cf222e; }
            QPushButton#btnGhost { background: transparent; color: #57606a; border: 1px solid transparent; font-size: 11px; }
            QPushButton#btnGhost:hover { background: #f0f2f5; }

            QFrame#toolbarDivider { min-width: 1px; max-width: 1px; min-height: 20px; max-height: 20px; background: #d0d7de; }

            QLabel#badgeDisconnected, QLabel#badgeSensor, QLabel#badgeNB {
                border-radius: 14px;
                padding: 4px 9px;
                font-size: 11px;
                font-family: 'IBM Plex Mono';
                font-weight: 500;
            }
            QLabel#badgeDisconnected { background: #f0f2f5; color: #8c959f; border: 1px solid #e1e4e8; }
            QLabel#badgeSensor { background: #eaf5ff; color: #0550ae; border: 1px solid #c8e1ff; }
            QLabel#badgeNB { background: #fff8c5; color: #9a6700; border: 1px solid #e6c87a; }

            QSplitter#body { background: #ffffff; }
            QTabWidget::pane { border: 1px solid #e1e4e8; border-top: none; background: #ffffff; }
            QTabBar::tab {
                background: #f8f9fa;
                border: none;
                border-right: 1px solid #e1e4e8;
                padding: 9px 12px;
                color: #8c959f;
                font-size: 12px;
                font-weight: 500;
            }
            QTabBar::tab:selected { color: #1a1d21; border-bottom: 2px solid #1a7f37; background: #ffffff; }

            QLabel#paneHeader {
                min-height: 32px;
                max-height: 32px;
                padding: 8px 16px;
                border-bottom: 1px solid #e1e4e8;
                color: #7a8694;
                font-size: 11px;
                font-weight: 700;
                letter-spacing: 1.2px;
            }
            QTextEdit#paneContent {
                border: none;
                border-radius: 0;
                padding: 12px 16px;
                background: #ffffff;
                color: #1a1d21;
                font-family: 'IBM Plex Mono';
                font-size: 12px;
            }
            QFrame#terminalBar {
                min-height: 40px; max-height: 40px;
                border-top: 1px solid #e1e4e8;
                background: #f8f9fa;
            }
            QLabel#prompt {
                color: #1a7f37;
                font-family: 'IBM Plex Mono';
                font-size: 15px;
                font-weight: 700;
            }
            QLineEdit#terminalInput {
                background: #ffffff;
                border: 1px solid #d0d7de;
                border-radius: 6px;
                color: #57606a;
                font-family: 'IBM Plex Mono';
                font-size: 12px;
                padding: 5px 8px;
            }
            QLineEdit#terminalInput:focus { border-color: #0969da; }
            QPushButton#sendBtn {
                background: #0969da;
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 6px 12px;
                font-size: 12px;
                font-weight: 600;
            }
            QPushButton#sendBtn:hover { background: #085ec4; }

            QFrame#section {
                border-top: 1px solid #e1e4e8;
                border-bottom: 1px solid #e1e4e8;
                background: #ffffff;
            }
            QLabel#sectionHeader {
                min-height: 34px;
                max-height: 34px;
                padding: 8px 14px;
                color: #7a8694;
                font-size: 11px;
                font-weight: 700;
                letter-spacing: 1.3px;
                background: #f8f9fa;
                border-bottom: 1px solid #e1e4e8;
            }
            QListWidget#sectionBody {
                border: none;
                border-radius: 0;
                background: #ffffff;
                color: #1a1d21;
                font-size: 11px;
            }
            QListWidget#sectionBody::item {
                padding: 8px 8px;
                border-bottom: 1px solid #eef1f5;
            }
            QPushButton#cmdBtn {
                background: #ffffff;
                border: 1px solid #d0d7de;
                border-radius: 6px;
                padding: 5px 9px;
                font-family: 'IBM Plex Mono';
                font-size: 11px;
                font-weight: 500;
                color: #1a1d21;
            }
            QPushButton#cmdBtn:hover { background: #f0f2f5; }
            QPushButton#generateBtn {
                background: #eafbe8;
                color: #1a7f37;
                border: 1px solid #1a7f37;
                border-radius: 8px;
                padding: 5px 11px;
                font-size: 11px;
                font-weight: 600;
            }

            QComboBox {
                background: #ffffff;
                border: 1px solid #d0d7de;
                border-radius: 6px;
                padding: 4px 8px;
                min-width: 135px;
                font-size: 11px;
            }

            QFrame#statusbar {
                min-height: 28px; max-height: 28px;
                background: #1a7f37;
                border-top: 1px solid #166d30;
            }
            QLabel#statusItem, QLabel#statusItemStrong {
                color: #ffffff;
                font-family: 'IBM Plex Mono';
                font-size: 11px;
            }
            QLabel#statusItemStrong { font-weight: 700; }
            """
        )

    def _wire_signals(self):
        self.win_close.clicked.connect(self.close)
        self.win_min.clicked.connect(self.showMinimized)
        self.win_max.clicked.connect(self._toggle_max_restore)

        self.scan_btn.clicked.connect(self.on_scan_toggle_clicked)
        self.connect_btn.clicked.connect(self.on_connect_clicked)
        self.disconnect_btn.clicked.connect(self.backend.disconnect_device)

        self.easy_btn.clicked.connect(partial(self.send_user_command, "1"))
        self.test_btn.clicked.connect(partial(self.send_user_command, "3"))
        self.nbshow_btn.clicked.connect(partial(self.send_user_command, "4"))
        self.generate_report_btn.clicked.connect(self.on_generate_report_clicked)

        self.send_btn.clicked.connect(self.on_send_clicked)
        self.command_input.returnPressed.connect(self.on_send_clicked)

        self.sort_combo.currentIndexChanged.connect(self.load_reports)
        self.refresh_reports_btn.clicked.connect(self.load_reports)
        self.report_list.itemDoubleClicked.connect(self.open_report_item)

        self.backend.devices_ready.connect(self.on_devices_ready)
        self.backend.connected.connect(self.on_connected)
        self.backend.disconnected.connect(self.on_disconnected)
        self.backend.rx_data.connect(self.on_rx_data)
        self.backend.tx_data.connect(self.on_tx_data)
        self.backend.status.connect(self.on_status)

    def _toggle_max_restore(self):
        if self.isMaximized():
            self.showNormal()
            return
        self.showMaximized()

    def _init_timers(self):
        self.scan_anim_timer = QTimer(self)
        self.scan_anim_timer.setInterval(350)
        self.scan_anim_timer.timeout.connect(self._tick_scan_button)

        self.report_timeout_timer = QTimer(self)
        self.report_timeout_timer.setSingleShot(True)
        self.report_timeout_timer.timeout.connect(self._on_report_timeout)

        self.clock_timer = QTimer(self)
        self.clock_timer.setInterval(1000)
        self.clock_timer.timeout.connect(self._update_clock)
        self.clock_timer.start()
        self._update_clock()

    def _set_disconnected_state(self):
        self.connected = False
        self.connect_btn.setEnabled(self.device_list.count() > 0)
        self.disconnect_btn.setEnabled(False)
        self.send_btn.setEnabled(False)
        self.command_input.setEnabled(False)
        self.generate_report_btn.setEnabled(False)
        self.connection_label.setText("● Disconnected")
        self.sensor_label.setText("Sensor Type: Unknown")
        self.sb_status.setText("● Disconnected")
        self._set_scan_button_state(self.live_scanning)

    def _set_scan_button_state(self, scanning: bool):
        self.live_scanning = scanning
        if scanning:
            self.scan_btn.setObjectName("btnDanger")
            self.scan_btn.style().unpolish(self.scan_btn)
            self.scan_btn.style().polish(self.scan_btn)
            if not self.scan_anim_timer.isActive():
                self.scan_anim_timer.start()
        else:
            self.scan_btn.setText("Start Scan")
            self.scan_btn.setObjectName("btnPrimary")
            self.scan_btn.style().unpolish(self.scan_btn)
            self.scan_btn.style().polish(self.scan_btn)
            self.scan_anim_timer.stop()
            self.scan_dot_count = 0

    def _tick_scan_button(self):
        if not self.live_scanning:
            return
        self.scan_dot_count = (self.scan_dot_count + 1) % 4
        dots = "." * self.scan_dot_count
        self.scan_btn.setText(f"Scanning{dots} ⏹")

    def _refresh_nbshow_label(self):
        self.nbshow_label.setText(f"NB_SHOW: {'ON' if self.nb_show_on else 'OFF'}")

    def on_scan_toggle_clicked(self):
        if self.live_scanning:
            self.backend.stop_live_scan()
            self._set_scan_button_state(False)
            return

        self.device_cache = []
        self.device_list.clear()
        self.backend.start_live_scan()
        self._set_scan_button_state(True)

    def on_devices_ready(self, devices):
        current_address = None
        cur_item = self.device_list.currentItem()
        if cur_item:
            cur_data = cur_item.data(Qt.UserRole)
            current_address = cur_data.get("address")

        self.device_cache = devices
        self.device_list.clear()

        color_map = {
            "manhole": QColor("#ef5350"),
            "wastebin": QColor("#66bb6a"),
            "tree_tilt": QColor("#64b5f6"),
        }

        selected_index = 0
        for d in devices:
            text = f"{d['sensor_label']} | {d['name']} | {d['address']} | RSSI {d['rssi']}"
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, d)
            item.setForeground(color_map.get(d.get("sensor_key"), QColor("#dbe7f5")))
            self.device_list.addItem(item)
            if current_address and d.get("address") == current_address:
                selected_index = self.device_list.count() - 1

        if devices:
            self.device_list.setCurrentRow(selected_index)
            self.connect_btn.setEnabled(True)
        else:
            self.connect_btn.setEnabled(False)

    def on_connect_clicked(self):
        item = self.device_list.currentItem()
        if not item:
            QMessageBox.warning(self, "No Device", "Please scan and select an NHR device first.")
            return

        d = item.data(Qt.UserRole)
        self.backend.connect_device(d["address"], d["name"])

    def on_connected(self, name, address, sensor_label):
        self._set_scan_button_state(False)
        self.connected = True
        self.connect_btn.setEnabled(False)
        self.disconnect_btn.setEnabled(True)
        self.send_btn.setEnabled(True)
        self.command_input.setEnabled(True)
        self.generate_report_btn.setEnabled(True)

        self.current_device_name = name
        self.current_sensor_label = sensor_label
        self.current_device_imei = self._extract_imei_from_name(name)

        self.connection_label.setText(f"● Connected")
        self.sensor_label.setText(f"Sensor Type: {sensor_label}")
        self.sb_status.setText(f"● Connected ({sensor_label})")

        self.nb_show_on = False
        self._refresh_nbshow_label()

        self.diagnostics = NetworkDiagnostics()

        self._ensure_report_folder()
        self._migrate_legacy_reports_for_device()
        self.load_reports()

    def on_disconnected(self):
        self._set_disconnected_state()
        self.connect_btn.setEnabled(self.device_list.count() > 0)

    def on_status(self, text):
        self.status_label.setText(f"Status: {text}")

    def on_rx_data(self, line):
        # line format from backend: [HH:MM:SS.mmm] payload
        ts, payload = self._split_timestamp_payload(line)
        self.diagnostics.add_log(ts, payload)

        self._append_rx_line(ts, payload)

        if self.report_pending and any(marker in payload for marker in self.report_end_markers):
            self._finalize_pdf_report("modem close marker detected")

    def _append_rx_line(self, ts: str, payload: str):
        esc = html.escape(payload)
        color = "#1a1d21"
        up = payload.upper()

        if any(k in up for k in ["ERROR", "FAIL", "DENIED"]):
            color = "#cf222e"
        elif any(k in up for k in ["PASS", "HEALTHY", "ACK", "SUCCESS"]):
            color = "#1a7f37"
        elif "AT+" in up:
            color = "#0969da"
        elif "TEST_PACKET" in up:
            color = "#9a6700"

        self.rx_text.append(f"<span style='color:#8c959f'>[{ts}]</span> <span style='color:{color}'>{esc}</span>")

    def on_tx_data(self, line):
        self.tx_text.append(html.escape(line))

    def on_send_clicked(self):
        cmd = self.command_input.text().strip()
        self.command_input.clear()
        self.send_user_command(cmd)

    def send_user_command(self, user_input: str):
        if not self.connected or not user_input:
            return

        mapped = default_bundle_command(user_input)
        command = mapped if mapped else user_input.strip()

        parts = split_bundle(command)
        if len(parts) == 1:
            self._send_single(parts[0])
            return

        self._send_bundle(parts, 0)

    def _send_bundle(self, parts, idx):
        if idx >= len(parts):
            return
        self._send_single(parts[idx])
        QTimer.singleShot(450, lambda: self._send_bundle(parts, idx + 1))

    def _send_single(self, cmd: str):
        c = cmd.strip()
        if not c:
            return

        if c.upper() == "NB_SHOW":
            self.nb_show_on = not self.nb_show_on
            self._refresh_nbshow_label()

        self.backend.send_command(c)

    def on_generate_report_clicked(self):
        if not self.connected:
            return
        if self.report_pending:
            self.on_status("Report generation already running")
            return

        self.report_pending = True
        self.report_timeout_timer.start(70000)

        if self.nb_show_on:
            self.on_status("Generate report: NB_SHOW is ON, sending TEST_PACKET")
            self._send_single("TEST_PACKET")
        else:
            self.on_status("Generate report: NB_SHOW is OFF, sending NB_SHOW then TEST_PACKET")
            self._send_single("NB_SHOW")
            QTimer.singleShot(600, lambda: self._send_single("TEST_PACKET"))

    def _on_report_timeout(self):
        if self.report_pending:
            self._finalize_pdf_report("timeout")

    def _finalize_pdf_report(self, reason: str):
        if not self.report_pending:
            return

        self.report_pending = False
        self.report_timeout_timer.stop()

        try:
            result = self.diagnostics.analyze_logs(self.current_device_imei)
            pdf_path = Path(self.pdf_generator.generate_report(result))
            target = self.current_report_dir / pdf_path.name

            if pdf_path.resolve() != target.resolve():
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists():
                    target.unlink()
                pdf_path.replace(target)
            else:
                target = pdf_path

            self.on_status(f"PDF report generated ({reason}): {target.name}")
            self.load_reports()
            self.open_report_path(target)
        except Exception as e:
            self.on_status(f"Report generation failed: {e}")

    def _update_clock(self):
        self.sb_time.setText(datetime.now().strftime("%I:%M:%S %p"))

    def _extract_imei_from_name(self, name: str) -> str:
        m = re.search(r"_(\d{6})$", name or "")
        if m:
            return "351469520" + m.group(1)
        return "000000000000000"

    def _sanitize_name(self, value: str) -> str:
        return re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("_") or "unknown_device"

    def _ensure_report_folder(self):
        dev = self._sanitize_name(self.current_device_name)
        self.current_report_dir = self.reports_root / dev
        self.current_report_dir.mkdir(parents=True, exist_ok=True)

    def _migrate_legacy_reports_for_device(self):
        if not self.current_report_dir:
            return

        # Pull matching legacy files from root reports into per-device folder.
        last4 = self.current_device_imei[-4:] if self.current_device_imei else ""
        if not last4:
            return

        for p in self.reports_root.iterdir():
            if not p.is_file():
                continue
            if p.suffix.lower() != ".pdf":
                continue

            if p.name.startswith(f"R{last4}-") or last4 in p.name:
                target = self.current_report_dir / p.name
                if not target.exists():
                    p.replace(target)

    def load_reports(self):
        self.report_list.clear()
        if not self.current_report_dir or not self.current_report_dir.exists():
            return

        files = [
            p for p in self.current_report_dir.iterdir()
            if p.is_file() and p.suffix.lower() in {".pdf", ".log", ".txt", ".md"}
        ]

        newest_first = self.sort_combo.currentIndex() == 0
        files.sort(key=lambda p: p.stat().st_mtime, reverse=newest_first)

        for p in files:
            mtime = datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")
            item = QListWidgetItem(f"{mtime} | {p.name}")
            item.setData(Qt.UserRole, str(p))
            self.report_list.addItem(item)

    def open_report_item(self, item: QListWidgetItem):
        self.open_report_path(Path(item.data(Qt.UserRole)))

    def open_report_path(self, path: Path):
        key = str(path.resolve())

        # Focus existing tab
        for i in range(self.viewer_tabs.count()):
            w = self.viewer_tabs.widget(i)
            if w and w.property("report_path") == key:
                self.viewer_tabs.setCurrentIndex(i)
                return

        tab = QWidget()
        tab.setProperty("report_path", key)
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(4, 4, 4, 4)

        if path.suffix.lower() == ".pdf" and PDF_EMBED_AVAILABLE:
            doc = QPdfDocument(tab)
            doc.load(str(path))
            view = QPdfView(tab)
            view.setDocument(doc)
            view.setPageMode(QPdfView.PageMode.MultiPage)
            view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
            tab._pdf_document = doc
            layout.addWidget(view)
        else:
            viewer = QTextEdit(tab)
            viewer.setReadOnly(True)
            viewer.setLineWrapMode(QTextEdit.NoWrap)
            viewer.setFont(QFont("Consolas", 10))
            if path.suffix.lower() == ".pdf":
                viewer.setPlainText(
                    "Embedded PDF viewer unavailable in this runtime.\n"
                    f"Open externally: {path}"
                )
            else:
                try:
                    viewer.setPlainText(path.read_text(encoding="utf-8", errors="ignore"))
                except Exception as e:
                    viewer.setPlainText(f"Failed to open report: {e}")
            layout.addWidget(viewer)

        idx = self.viewer_tabs.addTab(tab, path.name)
        self.viewer_tabs.setCurrentIndex(idx)

    def on_tab_close_requested(self, index: int):
        if index == 0:
            return
        w = self.viewer_tabs.widget(index)
        self.viewer_tabs.removeTab(index)
        if w:
            w.deleteLater()

    def _split_timestamp_payload(self, line: str):
        m = re.match(r"^\[(\d{2}:\d{2}:\d{2}(?:\.\d{3})?)\]\s*(.*)$", line)
        if m:
            return m.group(1), m.group(2)
        return datetime.now().strftime("%H:%M:%S"), line

    def closeEvent(self, event):
        self.backend.stop()
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
