from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtGui import QColor
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QSlider, QColorDialog, QFrame,
)

_SECTION_LABEL = "color:#aaaaaa; font-size:14px; margin-top:8px;"
_VALUE_LABEL = "color:#ffffff; font-size:16px;"
_BTN = """
    QPushButton {
        background-color: {bg}; border: 2px solid #555;
        border-radius: 6px; min-width: 48px; min-height: 30px;
    }
    QPushButton:pressed {{ border-color: #fff; }}
"""
_SAVE_BTN = """
    QPushButton {
        background-color: #0066cc; color: #fff;
        border: none; border-radius: 8px;
        font-size: 16px; padding: 10px 24px;
    }
    QPushButton:pressed { background-color: #0055aa; }
"""


class _ThresholdRow(QWidget):
    value_changed = pyqtSignal(int)
    color_changed = pyqtSignal(str)

    def __init__(self, label: str, value: int, color: str, min_v: int, max_v: int, parent=None):
        super().__init__(parent)
        self._color = color
        hbox = QHBoxLayout(self)
        hbox.setContentsMargins(0, 0, 0, 0)
        hbox.setSpacing(10)

        lbl = QLabel(label)
        lbl.setStyleSheet(_SECTION_LABEL)
        lbl.setFixedWidth(130)
        hbox.addWidget(lbl)

        self._slider = QSlider(Qt.Orientation.Horizontal)
        self._slider.setRange(min_v, max_v)
        self._slider.setValue(value)
        self._slider.setStyleSheet("""
            QSlider::groove:horizontal { height:6px; background:#333; border-radius:3px; }
            QSlider::handle:horizontal { width:22px; height:22px; margin:-8px 0;
                background:#ffffff; border-radius:11px; }
            QSlider::sub-page:horizontal { background:#0066cc; border-radius:3px; }
        """)
        hbox.addWidget(self._slider, 1)

        self._val_lbl = QLabel(str(value))
        self._val_lbl.setStyleSheet(_VALUE_LABEL)
        self._val_lbl.setFixedWidth(40)
        hbox.addWidget(self._val_lbl)

        self._color_btn = QPushButton()
        self._color_btn.setStyleSheet(_BTN.format(bg=color))
        self._color_btn.setToolTip("Tap to change color")
        self._color_btn.clicked.connect(self._pick_color)
        hbox.addWidget(self._color_btn)

        self._slider.valueChanged.connect(self._on_value)

    def _on_value(self, v: int):
        self._val_lbl.setText(str(v))
        self.value_changed.emit(v)

    def _pick_color(self):
        initial = QColor(self._color)
        color = QColorDialog.getColor(initial, self, "Choose Color",
                                      QColorDialog.ColorDialogOption.ShowAlphaChannel)
        if color.isValid():
            self._color = color.name()
            self._color_btn.setStyleSheet(_BTN.format(bg=self._color))
            self.color_changed.emit(self._color)

    def get_value(self) -> int:
        return self._slider.value()

    def get_color(self) -> str:
        return self._color


class ColorPanel(QWidget):
    """Configures BG threshold values and associated display colors."""
    settings_saved = pyqtSignal(dict)  # emits updated thresholds + colors sub-dicts

    def __init__(self, cfg: dict, parent=None):
        super().__init__(parent)
        self._cfg = cfg
        self._setup_ui()

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(8)

        title = QLabel("Display Colors")
        title.setStyleSheet("color:#ffffff; font-size:20px; font-weight:bold;")
        root.addWidget(title)

        desc = QLabel("Set thresholds (mg/dL) and the color shown for each range.")
        desc.setStyleSheet("color:#888; font-size:13px;")
        desc.setWordWrap(True)
        root.addWidget(desc)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color:#333;")
        root.addWidget(sep)

        t = self._cfg["thresholds"]
        c = self._cfg["colors"]

        self._urgent = _ThresholdRow("Urgent Low  <", t["urgent_low"], c["urgent_low"], 50, 100)
        root.addWidget(self._urgent)

        self._warn_low = _ThresholdRow("Warning Low  <", t["warning_low"], c["warning_low"], 60, 130)
        root.addWidget(self._warn_low)

        # Normal color (no threshold slider — it's the range between warning_low and warning_high)
        norm_row = QHBoxLayout()
        norm_lbl = QLabel("Normal Range")
        norm_lbl.setStyleSheet(_SECTION_LABEL)
        norm_lbl.setFixedWidth(130)
        norm_row.addWidget(norm_lbl)
        norm_row.addStretch()
        norm_range = QLabel(f"{t['warning_low']}–{t['warning_high']} mg/dL")
        norm_range.setStyleSheet(_VALUE_LABEL)
        norm_row.addWidget(norm_range)
        self._norm_color = c["normal"]
        self._norm_btn = QPushButton()
        self._norm_btn.setStyleSheet(_BTN.format(bg=self._norm_color))
        self._norm_btn.clicked.connect(self._pick_normal_color)
        norm_row.addWidget(self._norm_btn)
        root.addLayout(norm_row)
        self._norm_range_lbl = norm_range  # keep ref for updates

        self._warn_high = _ThresholdRow("Warning High  >", t["warning_high"], c["warning_high"], 130, 300)
        root.addWidget(self._warn_high)

        # Update normal range label whenever neighbors change
        self._warn_low.value_changed.connect(self._update_norm_range)
        self._warn_high.value_changed.connect(self._update_norm_range)

        root.addStretch()

        save_btn = QPushButton("Save Colors")
        save_btn.setStyleSheet(_SAVE_BTN)
        save_btn.clicked.connect(self._save)
        root.addWidget(save_btn)

    def _pick_normal_color(self):
        initial = QColor(self._norm_color)
        color = QColorDialog.getColor(initial, self, "Choose Normal Color")
        if color.isValid():
            self._norm_color = color.name()
            self._norm_btn.setStyleSheet(_BTN.format(bg=self._norm_color))

    def _update_norm_range(self):
        lo = self._warn_low.get_value()
        hi = self._warn_high.get_value()
        self._norm_range_lbl.setText(f"{lo}–{hi} mg/dL")

    def _save(self):
        result = {
            "thresholds": {
                "urgent_low": self._urgent.get_value(),
                "warning_low": self._warn_low.get_value(),
                "warning_high": self._warn_high.get_value(),
            },
            "colors": {
                "urgent_low": self._urgent.get_color(),
                "warning_low": self._warn_low.get_color(),
                "normal": self._norm_color,
                "warning_high": self._warn_high.get_color(),
            },
        }
        self.settings_saved.emit(result)
