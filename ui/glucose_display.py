import time
from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
)

import config

TREND_ARROWS = {
    "None":             "–",
    "DoubleUp":         "⇈",
    "SingleUp":         "↑",
    "FortyFiveUp":      "↗",
    "Flat":             "→",
    "FortyFiveDown":    "↘",
    "SingleDown":       "↓",
    "DoubleDown":       "⇊",
    "NotComputable":    "?",
    "RateOutOfRange":   "!",
}

STALE_SECONDS = 15 * 60   # 15 minutes


class GlucoseDisplay(QWidget):
    settings_requested = pyqtSignal()

    def __init__(self, cfg: dict, parent=None):
        super().__init__(parent)
        self._cfg = cfg
        self._value: int | None = None
        self._trend: str = "Flat"
        self._timestamp: int | None = None
        self._setup_ui()

        # Update the "last read X min ago" label every 30 seconds
        self._tick_timer = QTimer(self)
        self._tick_timer.timeout.connect(self._update_time_label)
        self._tick_timer.start(30_000)

    def _setup_ui(self):
        self.setStyleSheet("background-color: #000000;")
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(0)

        # Top bar
        top = QHBoxLayout()
        top.addStretch()
        gear_btn = QPushButton("⚙")
        gear_btn.setStyleSheet("""
            QPushButton { background:transparent; color:#444444; font-size:28px; border:none; padding:4px 8px; }
            QPushButton:pressed { color:#888888; }
        """)
        gear_btn.clicked.connect(self.settings_requested)
        top.addWidget(gear_btn)
        root.addLayout(top)

        root.addStretch(2)

        # Glucose number
        self._value_label = QLabel("---")
        self._value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        font = QFont()
        font.setPointSize(160)
        font.setBold(True)
        self._value_label.setFont(font)
        self._value_label.setStyleSheet("color: #ffffff;")
        root.addWidget(self._value_label)

        # Units label
        units = QLabel("mg/dL")
        units.setAlignment(Qt.AlignmentFlag.AlignCenter)
        units.setStyleSheet("color: #333333; font-size: 18px; margin-top: -10px;")
        root.addWidget(units)

        root.addSpacing(16)

        # Trend arrow + rate row
        trend_row = QHBoxLayout()
        trend_row.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._trend_label = QLabel("→")
        self._trend_label.setStyleSheet("color: #555555; font-size: 48px;")
        trend_row.addWidget(self._trend_label)
        root.addLayout(trend_row)

        root.addStretch(2)

        # Bottom status bar
        bottom = QHBoxLayout()
        self._time_label = QLabel("Waiting for data…")
        self._time_label.setStyleSheet("color: #333333; font-size: 14px;")
        bottom.addWidget(self._time_label)
        bottom.addStretch()

        # Swipe hint
        swipe_hint = QLabel("swipe for chart →")
        swipe_hint.setStyleSheet("color: #222222; font-size: 13px;")
        bottom.addWidget(swipe_hint)
        root.addLayout(bottom)

        # Stale data banner (hidden by default)
        self._stale_banner = QLabel("⚠  Reading is outdated — check your sensor")
        self._stale_banner.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._stale_banner.setStyleSheet("""
            QLabel {
                background-color: #3a1a00; color: #ffaa00;
                font-size: 14px; padding: 8px;
                border-top: 1px solid #7a3a00;
            }
        """)
        self._stale_banner.setVisible(False)
        root.addWidget(self._stale_banner)

    # ------------------------------------------------------------------ public

    def update_reading(self, value: int, trend: str, timestamp: int) -> None:
        self._value = value
        self._trend = trend
        self._timestamp = timestamp
        color = config.glucose_color(value, self._cfg)
        self._value_label.setText(str(value))
        self._value_label.setStyleSheet(f"color: {color};")
        self._trend_label.setText(TREND_ARROWS.get(trend, "→"))
        self._trend_label.setStyleSheet(f"color: {color}; font-size: 48px;")
        self._update_time_label()

    def update_config(self, cfg: dict) -> None:
        self._cfg = cfg
        if self._value is not None:
            self.update_reading(self._value, self._trend, self._timestamp)

    def show_error(self, message: str) -> None:
        self._time_label.setText(f"⚠ {message}")
        self._time_label.setStyleSheet("color: #ff6666; font-size: 14px;")

    # ------------------------------------------------------------------ private

    def _update_time_label(self) -> None:
        if self._timestamp is None:
            return
        elapsed = int(time.time()) - self._timestamp
        if elapsed < 60:
            text = "Just now"
        elif elapsed < 3600:
            mins = elapsed // 60
            text = f"{mins} min ago"
        else:
            hrs = elapsed // 3600
            text = f"{hrs}h ago"
        self._time_label.setText(f"Last read: {text}")
        self._time_label.setStyleSheet("color: #333333; font-size: 14px;")
        self._stale_banner.setVisible(elapsed > STALE_SECONDS)
