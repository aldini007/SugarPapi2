from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QFrame, QStackedWidget, QSizePolicy,
)

from services.wifi_manager import ScanWorker, ConnectWorker, current_network, current_ip, is_connected
from ui.keyboard import OnScreenKeyboard

_BTN = """
    QPushButton {
        background-color: #1e1e1e; color: #ffffff;
        border: 1px solid #444; border-radius: 8px;
        font-size: 15px; padding: 10px 16px;
    }
    QPushButton:pressed { background-color: #333; }
    QPushButton:disabled { color: #666; border-color: #333; }
"""
_BTN_PRIMARY = _BTN + "QPushButton { background-color: #0066cc; border-color: #0066cc; }"

_NET_ITEM = """
    QPushButton {{
        background-color: #1a1a1a; color: #ffffff;
        border: 1px solid #333; border-radius: 6px;
        font-size: 16px; padding: 14px 12px;
        text-align: left;
    }}
    QPushButton:pressed {{ background-color: #2a2a2a; }}
"""


def _signal_icon(signal: int) -> str:
    if signal >= 75:
        return "▂▄▆█"
    if signal >= 50:
        return "▂▄▆·"
    if signal >= 25:
        return "▂▄··"
    return "▂···"


class WifiPanel(QWidget):
    """
    Reusable WiFi config widget — used in both wizard and settings menu.
    """
    connected = pyqtSignal(str)   # emitted with SSID on success

    def __init__(self, parent=None):
        super().__init__(parent)
        self._networks: list[dict] = []
        self._selected_network: dict | None = None
        self._connect_worker = None
        self._scan_worker = None
        self._setup_ui()

    # ------------------------------------------------------------------ UI

    def _setup_ui(self):
        self._stack = QStackedWidget(self)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._stack)

        self._stack.addWidget(self._build_network_list())   # index 0
        self._stack.addWidget(self._build_password_page())  # index 1

        self._refresh_status()

    def _build_network_list(self) -> QWidget:
        page = QWidget()
        vbox = QVBoxLayout(page)
        vbox.setContentsMargins(16, 16, 16, 16)
        vbox.setSpacing(12)

        title = QLabel("WiFi Network")
        title.setStyleSheet("color:#ffffff; font-size:20px; font-weight:bold;")
        vbox.addWidget(title)

        self._status_label = QLabel("")
        self._status_label.setStyleSheet("color:#aaaaaa; font-size:14px;")
        self._status_label.setWordWrap(True)
        vbox.addWidget(self._status_label)

        self._scan_btn = QPushButton("Scan for Networks")
        self._scan_btn.setStyleSheet(_BTN_PRIMARY)
        self._scan_btn.clicked.connect(self._scan)
        vbox.addWidget(self._scan_btn)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")
        self._net_container = QWidget()
        self._net_layout = QVBoxLayout(self._net_container)
        self._net_layout.setContentsMargins(0, 0, 0, 0)
        self._net_layout.setSpacing(6)
        self._net_layout.addStretch()
        scroll.setWidget(self._net_container)
        vbox.addWidget(scroll)
        return page

    def _build_password_page(self) -> QWidget:
        page = QWidget()
        vbox = QVBoxLayout(page)
        vbox.setContentsMargins(16, 16, 16, 16)
        vbox.setSpacing(12)

        back_row = QHBoxLayout()
        back_btn = QPushButton("← Back")
        back_btn.setStyleSheet(_BTN)
        back_btn.clicked.connect(lambda: self._stack.setCurrentIndex(0))
        back_row.addWidget(back_btn)
        back_row.addStretch()
        vbox.addLayout(back_row)

        self._pwd_title = QLabel("Enter Password")
        self._pwd_title.setStyleSheet("color:#ffffff; font-size:18px; font-weight:bold;")
        vbox.addWidget(self._pwd_title)

        self._pwd_display = QLabel("Tap to enter password…")
        self._pwd_display.setStyleSheet("""
            QLabel { color:#ffffff; font-size:16px; background:#1a1a1a;
                     border:1px solid #444; border-radius:6px; padding:8px 10px; }
        """)
        vbox.addWidget(self._pwd_display)

        self._pwd_status = QLabel("")
        self._pwd_status.setStyleSheet("color:#aaaaaa; font-size:14px;")
        self._pwd_status.setWordWrap(True)
        vbox.addWidget(self._pwd_status)

        self._kbd = OnScreenKeyboard()
        self._kbd.text_changed.connect(self._on_pwd_text)
        self._kbd.submitted.connect(self._connect)
        vbox.addWidget(self._kbd)

        self._connect_btn = QPushButton("Connect")
        self._connect_btn.setStyleSheet(_BTN_PRIMARY)
        self._connect_btn.clicked.connect(lambda: self._connect(self._kbd.get_text()))
        vbox.addWidget(self._connect_btn)
        return page

    # ------------------------------------------------------------------ Logic

    def _refresh_status(self):
        net = current_network()
        ip = current_ip()
        if net:
            self._status_label.setText(f"Connected: {net}  •  {ip or 'no IP'}")
            self._status_label.setStyleSheet("color:#00cc44; font-size:14px;")
        else:
            self._status_label.setText("Not connected")
            self._status_label.setStyleSheet("color:#aaaaaa; font-size:14px;")

    def _scan(self):
        self._scan_btn.setEnabled(False)
        self._scan_btn.setText("Scanning…")
        self._clear_network_list()
        self._scan_worker = ScanWorker()
        self._scan_worker.done.connect(self._on_scan_done)
        self._scan_worker.finished.connect(lambda: (
            self._scan_btn.setEnabled(True),
            self._scan_btn.setText("Scan for Networks"),
        ))
        self._scan_worker.start()

    def _clear_network_list(self):
        while self._net_layout.count() > 1:  # keep the stretch
            item = self._net_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _on_scan_done(self, networks: list):
        self._networks = networks
        self._clear_network_list()
        if not networks:
            lbl = QLabel("No networks found.")
            lbl.setStyleSheet("color:#aaaaaa; font-size:15px; padding:8px;")
            self._net_layout.insertWidget(0, lbl)
            return
        for net in networks:
            icon = _signal_icon(net["signal"])
            lock = " 🔒" if net["secured"] else ""
            btn = QPushButton(f"{icon}  {net['ssid']}{lock}")
            btn.setStyleSheet(_NET_ITEM)
            btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            btn.clicked.connect(lambda _, n=net: self._select_network(n))
            self._net_layout.insertWidget(self._net_layout.count() - 1, btn)

    def _select_network(self, net: dict):
        self._selected_network = net
        self._pwd_title.setText(f"Connect to "{net['ssid']}"")
        self._kbd.set_text("")
        self._pwd_display.setText("Tap to enter password…")
        self._pwd_status.setText("")
        if not net["secured"]:
            self._connect("")
        else:
            self._stack.setCurrentIndex(1)

    def _on_pwd_text(self, text: str):
        self._pwd_display.setText("●" * len(text) if text else "Tap to enter password…")

    def _connect(self, password: str):
        if not self._selected_network:
            return
        self._connect_btn.setEnabled(False)
        self._pwd_status.setText("Connecting…")
        self._pwd_status.setStyleSheet("color:#aaaaaa; font-size:14px;")
        self._connect_worker = ConnectWorker(self._selected_network["ssid"], password)
        self._connect_worker.success.connect(self._on_connected)
        self._connect_worker.failure.connect(self._on_connect_fail)
        self._connect_worker.start()

    def _on_connected(self, ssid: str):
        self._connect_btn.setEnabled(True)
        self._stack.setCurrentIndex(0)
        self._refresh_status()
        self.connected.emit(ssid)

    def _on_connect_fail(self, msg: str):
        self._connect_btn.setEnabled(True)
        self._pwd_status.setText(f"✗ {msg}")
        self._pwd_status.setStyleSheet("color:#ff6666; font-size:14px;")

    def refresh(self):
        self._refresh_status()
