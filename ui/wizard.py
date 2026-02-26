from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QStackedWidget,
)

import config
from ui.wifi_panel import WifiPanel
from ui.dexcom_panel import DexcomPanel
from services.wifi_manager import is_connected

_BTN = """
    QPushButton {
        background-color: #1e1e1e; color: #ffffff;
        border: 1px solid #444; border-radius: 8px;
        font-size: 17px; padding: 12px 28px;
    }
    QPushButton:pressed { background-color: #333; }
    QPushButton:disabled { color: #555; border-color: #333; }
"""
_BTN_PRIMARY = _BTN + "QPushButton { background-color: #0066cc; border-color: #0066cc; }"

_DARK_BG = "background-color: #000000;"


class SetupWizard(QWidget):
    """
    First-run setup wizard.
    Emits `finished` when the user completes all steps and saves config.
    """
    finished = pyqtSignal()

    def __init__(self, cfg: dict, parent=None):
        super().__init__(parent)
        self._cfg = cfg
        self._wifi_connected = is_connected()
        self._dexcom_tested = False
        self.setStyleSheet(_DARK_BG)
        self._setup_ui()

    def _setup_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        # Step indicator
        self._step_label = QLabel("Step 1 of 3")
        self._step_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._step_label.setStyleSheet("color:#555555; font-size:14px; padding:8px;")
        outer.addWidget(self._step_label)

        # Page stack
        self._stack = QStackedWidget()
        outer.addWidget(self._stack, 1)

        self._stack.addWidget(self._build_welcome())   # 0
        self._stack.addWidget(self._build_wifi())      # 1
        self._stack.addWidget(self._build_dexcom())    # 2
        self._stack.addWidget(self._build_done())      # 3

        # Nav bar
        nav = QHBoxLayout()
        nav.setContentsMargins(24, 12, 24, 24)
        self._back_btn = QPushButton("← Back")
        self._back_btn.setStyleSheet(_BTN)
        self._back_btn.setVisible(False)
        self._back_btn.clicked.connect(self._go_back)
        nav.addWidget(self._back_btn)
        nav.addStretch()
        self._next_btn = QPushButton("Get Started")
        self._next_btn.setStyleSheet(_BTN_PRIMARY)
        self._next_btn.clicked.connect(self._go_next)
        nav.addWidget(self._next_btn)
        outer.addLayout(nav)

        self._update_nav()

    # ------------------------------------------------------------------ pages

    def _build_welcome(self) -> QWidget:
        page = QWidget()
        vbox = QVBoxLayout(page)
        vbox.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vbox.setSpacing(20)

        logo = QLabel("SugarPapi")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setStyleSheet("color:#ffffff; font-size:42px; font-weight:bold;")
        vbox.addWidget(logo)

        tagline = QLabel("Blood glucose — always in view.")
        tagline.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tagline.setStyleSheet("color:#555555; font-size:18px;")
        vbox.addWidget(tagline)

        desc = QLabel(
            "Let's get you set up in a couple of steps.\n"
            "You'll need your WiFi password and Dexcom login."
        )
        desc.setAlignment(Qt.AlignmentFlag.AlignCenter)
        desc.setStyleSheet("color:#777777; font-size:15px;")
        desc.setWordWrap(True)
        vbox.addWidget(desc)
        return page

    def _build_wifi(self) -> QWidget:
        page = QWidget()
        vbox = QVBoxLayout(page)
        vbox.setContentsMargins(0, 0, 0, 0)
        self._wifi_panel = WifiPanel()
        self._wifi_panel.connected.connect(self._on_wifi_connected)
        vbox.addWidget(self._wifi_panel)
        return page

    def _build_dexcom(self) -> QWidget:
        page = QWidget()
        vbox = QVBoxLayout(page)
        vbox.setContentsMargins(0, 0, 0, 0)
        self._dexcom_panel = DexcomPanel(self._cfg)
        self._dexcom_panel.test_passed.connect(self._on_dexcom_tested)
        self._dexcom_panel.credentials_saved.connect(self._on_dexcom_saved)
        vbox.addWidget(self._dexcom_panel)
        return page

    def _build_done(self) -> QWidget:
        page = QWidget()
        vbox = QVBoxLayout(page)
        vbox.setAlignment(Qt.AlignmentFlag.AlignCenter)
        vbox.setSpacing(20)

        check = QLabel("✓")
        check.setAlignment(Qt.AlignmentFlag.AlignCenter)
        check.setStyleSheet("color:#00cc44; font-size:72px;")
        vbox.addWidget(check)

        title = QLabel("You're all set!")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("color:#ffffff; font-size:28px; font-weight:bold;")
        vbox.addWidget(title)

        sub = QLabel("Your glucose readings will appear shortly.")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub.setStyleSheet("color:#777777; font-size:16px;")
        sub.setWordWrap(True)
        vbox.addWidget(sub)
        return page

    # ------------------------------------------------------------------ nav

    def _current_step(self) -> int:
        return self._stack.currentIndex()

    def _go_next(self):
        step = self._current_step()
        if step == 3:  # Done page — finish wizard
            self._finish()
            return
        self._stack.setCurrentIndex(step + 1)
        self._update_nav()

    def _go_back(self):
        step = self._current_step()
        if step > 0:
            self._stack.setCurrentIndex(step - 1)
            self._update_nav()

    def _update_nav(self):
        step = self._current_step()

        step_labels = ["", "Step 1 of 3", "Step 2 of 3", "Step 3 of 3"]
        self._step_label.setText(step_labels[step] if step < len(step_labels) else "")

        self._back_btn.setVisible(step > 0)

        if step == 0:
            self._next_btn.setText("Get Started")
            self._next_btn.setEnabled(True)
        elif step == 1:
            self._next_btn.setText("Next →")
            self._next_btn.setEnabled(self._wifi_connected)
        elif step == 2:
            self._next_btn.setText("Next →")
            self._next_btn.setEnabled(self._dexcom_tested)
        elif step == 3:
            self._next_btn.setText("Start Monitoring")
            self._next_btn.setEnabled(True)

    def _on_wifi_connected(self, ssid: str):
        self._wifi_connected = True
        self._update_nav()

    def _on_dexcom_tested(self):
        self._dexcom_tested = True
        self._update_nav()

    def _on_dexcom_saved(self, username: str, password: str, server: str):
        self._cfg["dexcom"]["username"] = username
        self._cfg["dexcom"]["password"] = password
        self._cfg["dexcom"]["server"] = server

    def _finish(self):
        # Save credentials from dexcom panel (in case user didn't tap Save explicitly)
        u, p, s = self._dexcom_panel.get_credentials()
        self._cfg["dexcom"]["username"] = u
        self._cfg["dexcom"]["password"] = p
        self._cfg["dexcom"]["server"] = s
        self._cfg["setup_complete"] = True
        config.save(self._cfg)
        self.finished.emit()
