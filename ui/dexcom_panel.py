from PyQt6.QtCore import pyqtSignal, Qt, QThread
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QStackedWidget, QSizePolicy,
)
from pydexcom import Dexcom
from pydexcom import errors as dexcom_errors

from ui.keyboard import OnScreenKeyboard

_FIELD_STYLE = """
    QLabel {
        color: #aaaaaa;
        font-size: 15px;
    }
"""
_VALUE_STYLE = """
    QLabel {
        color: #ffffff;
        font-size: 18px;
        background-color: #1a1a1a;
        border: 1px solid #444;
        border-radius: 6px;
        padding: 8px 10px;
    }
"""
_BTN = """
    QPushButton {
        background-color: #1e1e1e;
        color: #ffffff;
        border: 1px solid #444;
        border-radius: 8px;
        font-size: 16px;
        padding: 10px 20px;
    }
    QPushButton:pressed { background-color: #333; }
"""
_BTN_PRIMARY = _BTN + "QPushButton { background-color: #0066cc; border-color: #0066cc; }"


class _TestWorker(QThread):
    success = pyqtSignal()
    failure = pyqtSignal(str)

    def __init__(self, username, password, server, parent=None):
        super().__init__(parent)
        self._u, self._p, self._s = username, password, server

    def run(self):
        try:
            d = Dexcom(username=self._u, password=self._p, ous=self._s != "US")
            reading = d.get_current_glucose_reading()
            if reading is not None:
                self.success.emit()
            else:
                self.failure.emit("Connected but no current reading.")
        except dexcom_errors.AccountError:
            self.failure.emit("Invalid username or password.")
        except Exception as e:
            self.failure.emit(str(e))


class DexcomPanel(QWidget):
    """
    Reusable widget for Dexcom credential entry.
    Used by both the setup wizard and the settings menu.
    """
    credentials_saved = pyqtSignal(str, str, str)  # (username, password, server)
    test_passed = pyqtSignal()

    def __init__(self, cfg: dict, parent=None):
        super().__init__(parent)
        self._cfg = cfg
        self._active_field = None  # "username" or "password"
        self._username = cfg["dexcom"]["username"]
        self._password = cfg["dexcom"]["password"]
        self._server = cfg["dexcom"]["server"]
        self._worker = None
        self._setup_ui()

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        title = QLabel("Dexcom Account")
        title.setStyleSheet("color:#ffffff; font-size:20px; font-weight:bold;")
        root.addWidget(title)

        # Username field
        root.addWidget(self._field_label("Username / Email"))
        self._user_val = QLabel(self._username or "Tap to enter…")
        self._user_val.setStyleSheet(_VALUE_STYLE)
        self._user_val.setCursor(Qt.CursorShape.PointingHandCursor)
        self._user_val.mousePressEvent = lambda _: self._open_keyboard("username")
        root.addWidget(self._user_val)

        # Password field
        root.addWidget(self._field_label("Password"))
        self._pass_val = QLabel(self._masked_password())
        self._pass_val.setStyleSheet(_VALUE_STYLE)
        self._pass_val.setCursor(Qt.CursorShape.PointingHandCursor)
        self._pass_val.mousePressEvent = lambda _: self._open_keyboard("password")
        root.addWidget(self._pass_val)

        # Server selector
        root.addWidget(self._field_label("Server Region"))
        self._server_combo = QComboBox()
        self._server_combo.addItems(["US", "EU"])
        self._server_combo.setCurrentText(self._server)
        self._server_combo.setStyleSheet("""
            QComboBox {
                background-color: #1a1a1a; color: #fff;
                border: 1px solid #444; border-radius: 6px;
                font-size: 16px; padding: 8px 10px;
            }
            QComboBox::drop-down { border: none; }
            QComboBox QAbstractItemView { background:#1a1a1a; color:#fff; selection-background-color:#0066cc; }
        """)
        self._server_combo.currentTextChanged.connect(lambda t: setattr(self, "_server", t))
        root.addWidget(self._server_combo)

        # Status label
        self._status = QLabel("")
        self._status.setStyleSheet("color:#aaaaaa; font-size:14px;")
        self._status.setWordWrap(True)
        root.addWidget(self._status)

        # Buttons
        btn_row = QHBoxLayout()
        self._test_btn = QPushButton("Test Connection")
        self._test_btn.setStyleSheet(_BTN)
        self._test_btn.clicked.connect(self._test)
        btn_row.addWidget(self._test_btn)

        self._save_btn = QPushButton("Save")
        self._save_btn.setStyleSheet(_BTN_PRIMARY)
        self._save_btn.clicked.connect(self._save)
        btn_row.addWidget(self._save_btn)
        root.addLayout(btn_row)

        # Keyboard area (hidden until a field is tapped)
        self._kbd_stack = QStackedWidget()
        self._kbd_stack.setVisible(False)
        self._kbd = OnScreenKeyboard()
        self._kbd_stack.addWidget(self._kbd)
        root.addWidget(self._kbd_stack)

        self._kbd.text_changed.connect(self._on_kbd_text)
        self._kbd.submitted.connect(self._on_kbd_done)

    def _field_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setStyleSheet(_FIELD_STYLE)
        return lbl

    def _masked_password(self) -> str:
        return "●" * len(self._password) if self._password else "Tap to enter…"

    def _open_keyboard(self, field: str) -> None:
        self._active_field = field
        current = self._username if field == "username" else self._password
        self._kbd.set_text(current)
        self._kbd_stack.setVisible(True)

    def _on_kbd_text(self, text: str) -> None:
        if self._active_field == "username":
            self._username = text
            self._user_val.setText(text or "Tap to enter…")
        else:
            self._password = text
            self._pass_val.setText(self._masked_password())

    def _on_kbd_done(self, text: str) -> None:
        self._on_kbd_text(text)
        self._kbd_stack.setVisible(False)
        self._active_field = None

    def _test(self) -> None:
        if not self._username or not self._password:
            self._status.setText("Please enter username and password.")
            self._status.setStyleSheet("color:#ff6666; font-size:14px;")
            return
        self._status.setText("Testing connection…")
        self._status.setStyleSheet("color:#aaaaaa; font-size:14px;")
        self._test_btn.setEnabled(False)
        self._worker = _TestWorker(self._username, self._password, self._server)
        self._worker.success.connect(self._on_test_ok)
        self._worker.failure.connect(self._on_test_fail)
        self._worker.start()

    def _on_test_ok(self) -> None:
        self._status.setText("✓ Connection successful!")
        self._status.setStyleSheet("color:#00cc44; font-size:14px;")
        self._test_btn.setEnabled(True)
        self.test_passed.emit()

    def _on_test_fail(self, msg: str) -> None:
        self._status.setText(f"✗ {msg}")
        self._status.setStyleSheet("color:#ff6666; font-size:14px;")
        self._test_btn.setEnabled(True)

    def _save(self) -> None:
        self.credentials_saved.emit(self._username, self._password, self._server)
        self._status.setText("Saved.")
        self._status.setStyleSheet("color:#aaaaaa; font-size:14px;")

    def get_credentials(self) -> tuple[str, str, str]:
        return self._username, self._password, self._server

    def is_tested(self) -> bool:
        return "✓" in self._status.text()
