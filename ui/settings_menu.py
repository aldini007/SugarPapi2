from PyQt6.QtCore import pyqtSignal, Qt, QPropertyAnimation, QRect, QEasingCurve
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QFrame, QStackedWidget,
)

import config
from ui.dexcom_panel import DexcomPanel
from ui.wifi_panel import WifiPanel
from ui.color_panel import ColorPanel
from ui.update_panel import UpdatePanel

_SECTION_BTN = """
    QPushButton {
        background-color: #111111; color: #cccccc;
        border: none; border-bottom: 1px solid #222;
        font-size: 17px; padding: 16px 20px;
        text-align: left;
    }
    QPushButton:pressed { background-color: #1a1a1a; }
"""
_CLOSE_BTN = """
    QPushButton {
        background-color: transparent; color: #555555;
        border: none; font-size: 24px; padding: 4px 12px;
    }
    QPushButton:pressed { color: #888; }
"""


class SettingsMenu(QWidget):
    """
    Slide-in settings panel.  Parent must call show_menu() / hide_menu().
    Emits config_updated(cfg) when any sub-panel saves changes.
    Emits wizard_requested when the user taps Re-run Setup.
    """
    config_updated = pyqtSignal(dict)
    wizard_requested = pyqtSignal()
    closed = pyqtSignal()

    # Section indices
    _SECTION_LIST = 0
    _SECTION_DEXCOM = 1
    _SECTION_WIFI = 2
    _SECTION_COLORS = 3
    _SECTION_UPDATES = 4

    def __init__(self, cfg: dict, parent: QWidget):
        super().__init__(parent)
        self._cfg = cfg
        self._setup_ui()
        self.hide()

    def _setup_ui(self):
        self.setStyleSheet("background-color: #0d0d0d;")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Header
        header = QHBoxLayout()
        header.setContentsMargins(20, 16, 8, 16)
        title = QLabel("Settings")
        title.setStyleSheet("color:#ffffff; font-size:22px; font-weight:bold;")
        header.addWidget(title)
        header.addStretch()
        close_btn = QPushButton("✕")
        close_btn.setStyleSheet(_CLOSE_BTN)
        close_btn.clicked.connect(self.hide_menu)
        header.addWidget(close_btn)
        outer.addLayout(header)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("background-color:#222222; max-height:1px;")
        outer.addWidget(sep)

        # Inner stack: list vs sub-panels
        self._stack = QStackedWidget()
        outer.addWidget(self._stack, 1)

        self._stack.addWidget(self._build_section_list())          # 0
        self._stack.addWidget(DexcomPanel(self._cfg))              # 1
        self._stack.addWidget(WifiPanel())                         # 2
        self._stack.addWidget(ColorPanel(self._cfg))               # 3
        self._stack.addWidget(UpdatePanel())                       # 4

        # Wire sub-panel signals
        dexcom: DexcomPanel = self._stack.widget(self._SECTION_DEXCOM)
        dexcom.credentials_saved.connect(self._on_dexcom_saved)

        colors: ColorPanel = self._stack.widget(self._SECTION_COLORS)
        colors.settings_saved.connect(self._on_colors_saved)

    def _build_section_list(self) -> QWidget:
        page = QWidget()
        vbox = QVBoxLayout(page)
        vbox.setContentsMargins(0, 0, 0, 0)
        vbox.setSpacing(0)

        sections = [
            ("👤  Dexcom Account", self._SECTION_DEXCOM),
            ("📶  WiFi Network",   self._SECTION_WIFI),
            ("🎨  Display Colors", self._SECTION_COLORS),
            ("⬆  Software Update", self._SECTION_UPDATES),
        ]
        for label, idx in sections:
            btn = QPushButton(label)
            btn.setStyleSheet(_SECTION_BTN)
            btn.clicked.connect(lambda _, i=idx: self._open_section(i))
            vbox.addWidget(btn)

        # System section
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("background-color:#1a1a1a; max-height:1px; margin-top:16px;")
        vbox.addWidget(sep)

        wizard_btn = QPushButton("↺  Re-run Setup Wizard")
        wizard_btn.setStyleSheet(_SECTION_BTN + "QPushButton { color:#666; font-size:15px; }")
        wizard_btn.clicked.connect(self._rerun_wizard)
        vbox.addWidget(wizard_btn)

        version_lbl = QLabel(f"SugarPapi  v{config.get_version()}")
        version_lbl.setStyleSheet("color:#333333; font-size:12px; padding:16px 20px 8px;")
        vbox.addWidget(version_lbl)

        vbox.addStretch()
        return page

    def _open_section(self, idx: int) -> None:
        widget = self._stack.widget(idx)
        # Inject back-button behaviour by wrapping in a container with a back row
        self._stack.setCurrentIndex(idx)
        # Embed a back arrow in sub-panels via the stack's title area
        # (handled by _back_to_list called from the sub-panel's own header)

    def _back_to_list(self) -> None:
        self._stack.setCurrentIndex(self._SECTION_LIST)

    # ------------------------------------------------------------------ signal handlers

    def _on_dexcom_saved(self, username: str, password: str, server: str) -> None:
        self._cfg["dexcom"]["username"] = username
        self._cfg["dexcom"]["password"] = password
        self._cfg["dexcom"]["server"] = server
        config.save(self._cfg)
        self.config_updated.emit(self._cfg)

    def _on_colors_saved(self, updates: dict) -> None:
        self._cfg["thresholds"].update(updates["thresholds"])
        self._cfg["colors"].update(updates["colors"])
        config.save(self._cfg)
        self.config_updated.emit(self._cfg)

    def _rerun_wizard(self) -> None:
        self._cfg["setup_complete"] = False
        config.save(self._cfg)
        self.hide_menu()
        self.wizard_requested.emit()

    # ------------------------------------------------------------------ show/hide

    def show_menu(self) -> None:
        parent = self.parent()
        pw, ph = parent.width(), parent.height()
        panel_w = int(pw * 0.62)
        self.setGeometry(pw, 0, panel_w, ph)
        self.show()
        self.raise_()
        anim = QPropertyAnimation(self, b"geometry", self)
        anim.setDuration(220)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.setStartValue(QRect(pw, 0, panel_w, ph))
        anim.setEndValue(QRect(pw - panel_w, 0, panel_w, ph))
        anim.start()
        self._anim = anim  # keep ref

    def hide_menu(self) -> None:
        parent = self.parent()
        pw, ph = parent.width(), parent.height()
        panel_w = self.width()
        anim = QPropertyAnimation(self, b"geometry", self)
        anim.setDuration(200)
        anim.setEasingCurve(QEasingCurve.Type.InCubic)
        anim.setStartValue(QRect(pw - panel_w, 0, panel_w, ph))
        anim.setEndValue(QRect(pw, 0, panel_w, ph))
        anim.finished.connect(self._on_hidden)
        anim.start()
        self._anim = anim

    def _on_hidden(self) -> None:
        self.hide()
        self._stack.setCurrentIndex(self._SECTION_LIST)
        self.closed.emit()

    def update_config(self, cfg: dict) -> None:
        self._cfg = cfg
