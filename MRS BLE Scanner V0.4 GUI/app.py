"""
app.py — MRS BLE Scanner V0.4 GUI
Hosts the HTML frontend inside a QWebEngineView.
Python ↔ JavaScript bridge via QWebChannel.
"""

import json
import re
import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, QPoint, QRect, Qt, QTimer, QUrl, Slot
from PySide6.QtGui import QCursor, QIcon
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QMainWindow, QVBoxLayout, QWidget

from ble_backend import BleBackend
from NetworkDiagnostics import NetworkDiagnostics
from PDFReportGenerator import PDFReportGenerator
from command_intelligence import default_bundle_command, split_bundle


# ---------------------------------------------------------------------------
# Bridge — all public @Slot methods callable from JS as window.backend.*
# ---------------------------------------------------------------------------

class Bridge(QObject):

    def __init__(self, view: QWebEngineView, win: QMainWindow, ble: BleBackend, parent=None):
        super().__init__(parent)
        self._view = view
        self._win  = win
        self._ble  = ble

        # PyInstaller paths
        if getattr(sys, 'frozen', False):
            self._bundle_dir = Path(sys._MEIPASS)
            self._app_dir = Path(sys.executable).parent
        else:
            self._app_dir = Path(__file__).resolve().parent
            self._bundle_dir = self._app_dir

        self._reports_root = self._app_dir / "reports"
        self._reports_root.mkdir(parents=True, exist_ok=True)
        self._quick_commands_path = self._app_dir / "quick_commands.json"
        self._current_report_dir: Path | None = None
        self._current_device_name  = ""
        self._current_device_imei  = "000000000000000"
        self._current_sensor_label = "Unknown"
        self._nb_show_on     = False
        self._report_pending = False
        self._diagnostics    = NetworkDiagnostics()
        self._pdf_generator  = PDFReportGenerator()

        self._report_timeout = QTimer(self)
        self._report_timeout.setSingleShot(True)
        self._report_timeout.timeout.connect(self._on_report_timeout)

        self._report_end_markers = [
            "AT+CIPCLOSE", "AT+NETCLOSE", "+QCSLEEP: HIB2",
            "QCSLEEP=0", "AT+CFUN=0", "AT+CFUN=4",
        ]

        self._quick_commands_path = self._app_dir / "quick_commands.json"
        self._quick_commands = self._load_quick_commands()

        ble.devices_ready.connect(self._on_devices_ready)
        ble.connected.connect(self._on_connected)
        ble.disconnected.connect(self._on_disconnected)
        ble.rx_data.connect(self._on_rx_data)
        ble.tx_data.connect(self._on_tx_data)
        ble.status.connect(self._on_status)

    # ── JS helpers ──────────────────────────────────────────────────────────

    def _js(self, script: str):
        self._view.page().runJavaScript(script)

    def _emit(self, event: str, payload=None):
        safe = json.dumps(payload if payload is not None else {})
        self._js(f"window.backendEvent && window.backendEvent({json.dumps(event)}, {safe})")

    # ── Window control slots (called directly from JS) ───────────────────────

    @Slot()
    def minimizeWindow(self):
        self._win.showMinimized()

    @Slot()
    def maximizeWindow(self):
        if self._win.isMaximized():
            self._win.showNormal()
        else:
            self._win.showMaximized()

    @Slot()
    def closeWindow(self):
        self._win.close()

    @Slot(int)
    def startSystemResize(self, edge_flags: int):
        """Called from JS edge zones — delegates to OS native resize."""
        handle = self._win.windowHandle()
        if handle:
            handle.startSystemResize(Qt.Edges(edge_flags))

    @Slot()
    def startSystemMove(self):
        """Called from JS titlebar drag — delegates to OS native move."""
        handle = self._win.windowHandle()
        if handle:
            handle.startSystemMove()

    # ── BLE control slots ────────────────────────────────────────────────────

    @Slot()
    def startScan(self):
        self._ble.start_live_scan()

    @Slot()
    def stopScan(self):
        self._ble.stop_live_scan()

    @Slot(str, str)
    def connectDeviceFull(self, address: str, name: str):
        self._ble.connect_device(address, name)

    @Slot()
    def disconnectDevice(self):
        self._ble.disconnect_device()

    @Slot(str)
    def sendCommand(self, user_input: str):
        cmd = user_input.strip()
        if not cmd:
            return
        mapped  = default_bundle_command(cmd)
        command = mapped if mapped else cmd
        parts   = split_bundle(command)
        if len(parts) == 1:
            self._send_single(parts[0])
        else:
            self._send_bundle(parts, 0)

    @Slot()
    def generateReport(self):
        if self._report_pending:
            self._on_status("Report generation already running")
            return
        self._report_pending = True
        self._report_timeout.start(70_000)
        if self._nb_show_on:
            self._on_status("Generate report: sending TEST_PACKET")
            self._send_single("TEST_PACKET")
        else:
            self._on_status("Generate report: sending NB_SHOW then TEST_PACKET")
            self._send_single("NB_SHOW")
            QTimer.singleShot(600, lambda: self._send_single("TEST_PACKET"))

    @Slot(result=str)
    def getQuickCommands(self) -> str:
        return json.dumps(self._quick_commands)

    @Slot(str)
    def saveQuickCommands(self, json_str: str):
        try:
            data = json.loads(json_str)
            if isinstance(data, list):
                self._quick_commands = data
                self._quick_commands_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
                self._emit("quickCommandsSaved", {})
        except Exception as e:
            self._on_status(f"Save quick commands failed: {e}")

    @Slot(result=str)
    def getReports(self) -> str:
        return json.dumps(self._list_reports())

    @Slot(str, result=str)
    def openReport(self, path_str: str) -> str:
        p = Path(path_str)
        if not p.exists():
            return ""
        if p.suffix.lower() in {".log", ".txt", ".md"}:
            try:
                return p.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                return ""
        return p.as_uri()

    # ── BLE signal receivers ─────────────────────────────────────────────────

    def _on_devices_ready(self, devices: list):
        self._emit("devicesReady", {"devices": devices})

    def _on_connected(self, name: str, address: str, sensor_label: str):
        self._current_device_name  = name
        self._current_sensor_label = sensor_label
        self._current_device_imei  = self._extract_imei(name)
        self._nb_show_on = False
        self._diagnostics = NetworkDiagnostics()
        self._ensure_report_folder()
        self._migrate_legacy_reports()
        self._emit("connected", {
            "name": name, "address": address,
            "sensorLabel": sensor_label, "imei": self._current_device_imei,
        })
        self._emit("reportsReady", {"reports": self._list_reports()})

    def _on_disconnected(self):
        self._emit("disconnected", {})

    def _on_rx_data(self, line: str):
        ts, payload = self._split_ts(line)
        self._diagnostics.add_log(ts, payload)
        if self._report_pending and any(m in payload for m in self._report_end_markers):
            self._finalize_report("modem close marker detected")
        up  = payload.upper()
        tag = "rx"
        if any(k in up for k in ["ERROR", "FAIL", "DENIED"]):  tag = "err"
        elif "AT+" in up:                                        tag = "at"
        elif "TEST_PACKET" in up:                               tag = "cmd"
        elif any(k in up for k in ["PASS", "HEALTHY", "ACK"]): tag = "ok"
        self._emit("rxData", {"ts": ts, "payload": payload, "tag": tag})

    def _on_tx_data(self, line: str):
        self._emit("txData", {"line": line})

    def _on_status(self, text: str):
        self._emit("status", {"text": text})

    # ── Internal helpers ─────────────────────────────────────────────────────

    def _send_single(self, cmd: str):
        c = cmd.strip()
        if not c:
            return
        if c.upper() == "NB_SHOW":
            self._nb_show_on = not self._nb_show_on
            self._emit("nbShowState", {"on": self._nb_show_on})
        self._ble.send_command(c)

    def _send_bundle(self, parts: list, idx: int):
        if idx >= len(parts):
            return
        self._send_single(parts[idx])
        QTimer.singleShot(450, lambda: self._send_bundle(parts, idx + 1))

    def _on_report_timeout(self):
        if self._report_pending:
            self._finalize_report("timeout")

    def _finalize_report(self, reason: str):
        if not self._report_pending:
            return
        self._report_pending = False
        self._report_timeout.stop()
        try:
            result   = self._diagnostics.analyze_logs(self._current_device_imei)
            pdf_path = Path(self._pdf_generator.generate_report(result))
            if self._current_report_dir:
                target = self._current_report_dir / pdf_path.name
                if pdf_path.resolve() != target.resolve():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    if target.exists(): target.unlink()
                    pdf_path.replace(target)
                else:
                    target = pdf_path
            else:
                target = pdf_path
            self._on_status(f"PDF report generated ({reason}): {target.name}")
            self._emit("reportReady",  {"name": target.name, "path": str(target), "uri": target.as_uri()})
            self._emit("reportsReady", {"reports": self._list_reports()})
        except Exception as e:
            self._on_status(f"Report generation failed: {e}")

    def _list_reports(self) -> list:
        if not self._current_report_dir or not self._current_report_dir.exists():
            return []
        files = [p for p in self._current_report_dir.iterdir()
                 if p.is_file() and p.suffix.lower() in {".pdf", ".log", ".txt", ".md"}]
        files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        return [{"name": p.name, "path": str(p),
                 "mtime": datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M")}
                for p in files]

    def _extract_imei(self, name: str) -> str:
        m = re.search(r"_(\d{6})$", name or "")
        return "351469520" + m.group(1) if m else "000000000000000"

    def _sanitize(self, value: str) -> str:
        return re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("_") or "unknown_device"

    def _ensure_report_folder(self):
        self._current_report_dir = self._reports_root / self._sanitize(self._current_device_name)
        self._current_report_dir.mkdir(parents=True, exist_ok=True)

    def _migrate_legacy_reports(self):
        if not self._current_report_dir:
            return
        last4 = self._current_device_imei[-4:]
        if not last4:
            return
        for p in self._reports_root.iterdir():
            if p.is_file() and p.suffix.lower() == ".pdf":
                if p.name.startswith(f"R{last4}-") or last4 in p.name:
                    target = self._current_report_dir / p.name
                    if not target.exists():
                        p.replace(target)

    def _split_ts(self, line: str):
        m = re.match(r"^\[(\d{2}:\d{2}:\d{2}(?:\.\d{3})?)\]\s*(.*)$", line)
        if m: return m.group(1), m.group(2)
        return datetime.now().strftime("%H:%M:%S"), line

    def _load_quick_commands(self) -> list:
        if self._quick_commands_path.exists():
            try:
                data = json.loads(self._quick_commands_path.read_text(encoding="utf-8"))
                if isinstance(data, list) and data:
                    return data
            except Exception:
                pass
        return [
            {"label": "EasyTest",    "command": "NB_SHOW+TEST_PACKET", "color": "green"},
            {"label": "TEST_PACKET", "command": "TEST_PACKET",          "color": "blue"},
            {"label": "NB_SHOW",     "command": "NB_SHOW",              "color": "yellow"},
        ]


# ---------------------------------------------------------------------------
# MainWindow — frameless, with edge-resize and titlebar-drag
# ---------------------------------------------------------------------------

EDGE = 6  # px distance from edge to trigger resize

class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()
        
        # PyInstaller paths
        if getattr(sys, 'frozen', False):
            bundle_dir = Path(sys._MEIPASS)
        else:
            bundle_dir = Path(__file__).resolve().parent

        logo_path = bundle_dir / "MRS-Logo.png"
        html_path = bundle_dir / "mrs_ble_scanner.html"

        self.setWindowTitle("MRS BLE Scanner V0.4")
        self.resize(1560, 920)
        self.setMinimumSize(900, 600)
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.Window)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, False)

        if logo_path.exists():
            self.setWindowIcon(QIcon(str(logo_path)))

        # Enable mouse tracking for cursor updates when no button pressed
        self.setMouseTracking(True)

        self._ble  = BleBackend()
        self._view = QWebEngineView(self)
        self._view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self._view.setMouseTracking(True)

        self._channel = QWebChannel(self._view.page())
        self._bridge  = Bridge(self._view, self, self._ble, parent=self)
        self._channel.registerObject("backend", self._bridge)
        self._view.page().setWebChannel(self._channel)

        central = QWidget(self)
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._view)

        self._view.load(QUrl.fromLocalFile(str(html_path)))
        self._view.loadFinished.connect(self._on_load_finished)

        # Resize / drag state
        self._resize_dir  = None   # active resize direction string e.g. "se"
        self._resize_start_pos  = QPoint()
        self._resize_start_geom = QRect()

    # ── Web channel injection ────────────────────────────────────────────────

    def _on_load_finished(self, ok: bool):
        if not ok:
            return
        self._view.page().runJavaScript("""
            if (typeof QWebChannel === 'undefined') {
                var s = document.createElement('script');
                s.src = 'qrc:///qtwebchannel/qwebchannel.js';
                s.onload = function() { _initChannel(); };
                document.head.appendChild(s);
            } else { _initChannel(); }
            function _initChannel() {
                new QWebChannel(qt.webChannelTransport, function(channel) {
                    window.backend = channel.objects.backend;
                    window.dispatchEvent(new CustomEvent('backendReady'));
                });
            }
        """)

    # ── Edge-resize helpers ──────────────────────────────────────────────────

    def _get_edge(self, pos: QPoint) -> str | None:
        """Return a direction string ('n','s','e','w','ne','nw','se','sw') or None."""
        r = self.rect()
        x, y = pos.x(), pos.y()
        n = y < EDGE
        s = y > r.height() - EDGE
        w = x < EDGE
        e = x > r.width()  - EDGE
        if n and w: return "nw"
        if n and e: return "ne"
        if s and w: return "sw"
        if s and e: return "se"
        if n: return "n"
        if s: return "s"
        if w: return "w"
        if e: return "e"
        return None

    _CURSOR_MAP = {
        "n":  Qt.CursorShape.SizeVerCursor,
        "s":  Qt.CursorShape.SizeVerCursor,
        "w":  Qt.CursorShape.SizeHorCursor,
        "e":  Qt.CursorShape.SizeHorCursor,
        "nw": Qt.CursorShape.SizeFDiagCursor,
        "se": Qt.CursorShape.SizeFDiagCursor,
        "ne": Qt.CursorShape.SizeBDiagCursor,
        "sw": Qt.CursorShape.SizeBDiagCursor,
    }

    def _apply_resize(self, global_pos: QPoint):
        dx = global_pos.x() - self._resize_start_pos.x()
        dy = global_pos.y() - self._resize_start_pos.y()
        g  = QRect(self._resize_start_geom)
        d  = self._resize_dir

        if "e" in d: g.setRight( max(g.left()   + self.minimumWidth(),  g.right()  + dx))
        if "s" in d: g.setBottom(max(g.top()    + self.minimumHeight(), g.bottom() + dy))
        if "w" in d: g.setLeft(  min(g.right()  - self.minimumWidth(),  g.left()   + dx))
        if "n" in d: g.setTop(   min(g.bottom() - self.minimumHeight(), g.top()    + dy))
        self.setGeometry(g)

    # ── Qt mouse events ──────────────────────────────────────────────────────

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            edge = self._get_edge(event.position().toPoint())
            if edge:
                self._resize_dir        = edge
                self._resize_start_pos  = event.globalPosition().toPoint()
                self._resize_start_geom = self.geometry()
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        # Update cursor when not actively resizing
        if not (event.buttons() & Qt.MouseButton.LeftButton):
            edge = self._get_edge(event.position().toPoint())
            if edge:
                self.setCursor(self._CURSOR_MAP[edge])
            else:
                self.setCursor(Qt.CursorShape.ArrowCursor)

        # Perform resize if active
        if self._resize_dir and (event.buttons() & Qt.MouseButton.LeftButton):
            self._apply_resize(event.globalPosition().toPoint())
            event.accept()
            return

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self._resize_dir:
            self._resize_dir = None
            self.setCursor(Qt.CursorShape.ArrowCursor)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def closeEvent(self, event):
        self._ble.stop()
        super().closeEvent(event)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    app = QApplication(sys.argv)
    app.setApplicationName("MRS BLE Scanner")
    app.setApplicationVersion("0.4.0")
    win = MainWindow()
    win.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
