import sys
import traceback
from pathlib import Path

from PySide6.QtCore import QThread, Signal, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QProgressBar,
    QVBoxLayout,
    QWidget,
    QMessageBox,
)


class LoaderThread(QThread):
    loaded = Signal(object)
    failed = Signal(str)

    def run(self):
        try:
            # Import in background so the splash stays responsive.
            import app as app_module

            self.loaded.emit(app_module.MainWindow)
        except Exception:
            self.failed.emit(traceback.format_exc())


class SplashWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MRS BLE Scanner")
        self.setFixedSize(520, 180)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)

        title = QLabel("MRS BLE Scanner V0.4")
        title.setStyleSheet("font-size: 20px; font-weight: 700;")

        subtitle = QLabel("Loading modules and preparing Bluetooth services...")
        subtitle.setStyleSheet("font-size: 13px;")

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)  # Indeterminate (animated busy bar)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(14)

        self.status = QLabel("Please wait...")
        self.status.setStyleSheet("font-size: 12px; color: #666;")

        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addWidget(self.progress)
        layout.addWidget(self.status)


class Launcher:
    def __init__(self):
        self.app = QApplication(sys.argv)
        logo_path = Path(__file__).resolve().parent / "MRS-Logo.png"
        if logo_path.exists():
            self.app.setWindowIcon(QIcon(str(logo_path)))
        self.splash = SplashWindow()
        self.loader = LoaderThread()
        self.main_window = None

        self.loader.loaded.connect(self.on_loaded)
        self.loader.failed.connect(self.on_failed)

    def run(self):
        self.splash.show()
        self.loader.start()
        return self.app.exec()

    def on_loaded(self, main_window_cls):
        self.status("Opening application window...")
        self.main_window = main_window_cls()
        self.main_window.show()
        self.splash.close()

    def on_failed(self, error_text):
        self.splash.close()
        QMessageBox.critical(
            None,
            "Startup Error",
            "Failed to start MRS BLE Scanner GUI.\n\n"
            "Run Install_Dependencies.bat, then try again.\n\n"
            f"Details:\n{error_text}",
        )
        self.app.quit()

    def status(self, text):
        self.splash.status.setText(text)


if __name__ == "__main__":
    launcher = Launcher()
    sys.exit(launcher.run())
