import time
from datetime import datetime

import numpy as np
import pyqtgraph as pg
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QPen
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel,
)

import config
from services import glucose_storage

pg.setConfigOption("background", "k")
pg.setConfigOption("foreground", "w")

_TAB_BASE = """
    QPushButton {
        background-color: #111111; color: #555555;
        border: 1px solid #333; border-radius: 6px;
        font-size: 15px; padding: 8px 16px;
    }
"""
_TAB_ACTIVE = """
    QPushButton {
        background-color: #1a3a5c; color: #ffffff;
        border: 1px solid #0066cc; border-radius: 6px;
        font-size: 15px; padding: 8px 16px;
    }
"""
HOUR_OPTIONS = [6, 12, 24, 48]


class ChartDisplay(QWidget):
    back_requested = pyqtSignal()   # user swiped right or tapped back

    def __init__(self, cfg: dict, parent=None):
        super().__init__(parent)
        self._cfg = cfg
        self._hours = 6
        self._setup_ui()

    def _setup_ui(self):
        self.setStyleSheet("background-color: #000000;")
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)

        # Top bar: back + time tabs
        top = QHBoxLayout()
        back_btn = QPushButton("←")
        back_btn.setStyleSheet("""
            QPushButton { background:transparent; color:#444; font-size:24px; border:none; padding:4px 10px; }
            QPushButton:pressed { color:#888; }
        """)
        back_btn.clicked.connect(self.back_requested)
        top.addWidget(back_btn)
        top.addStretch()

        self._tab_btns: dict[int, QPushButton] = {}
        for h in HOUR_OPTIONS:
            btn = QPushButton(f"{h}H")
            btn.setStyleSheet(_TAB_BASE)
            btn.clicked.connect(lambda _, hours=h: self._set_hours(hours))
            self._tab_btns[h] = btn
            top.addWidget(btn)

        root.addLayout(top)

        # pyqtgraph PlotWidget
        self._plot = pg.PlotWidget()
        self._plot.setMouseEnabled(x=False, y=False)
        self._plot.showGrid(x=False, y=True, alpha=0.15)
        self._plot.setLabel("left", "mg/dL", color="#555555", size="12pt")
        self._plot.setYRange(40, 400, padding=0.05)
        self._plot.getAxis("bottom").setStyle(tickFont=pg.QtGui.QFont("monospace", 10))
        self._plot.getAxis("left").setStyle(tickFont=pg.QtGui.QFont("monospace", 10))
        self._plot.getAxis("bottom").setTextPen(pg.mkPen("#555555"))
        self._plot.getAxis("left").setTextPen(pg.mkPen("#555555"))
        root.addWidget(self._plot)

        # Empty state label
        self._empty_label = QLabel("No data for this time range")
        self._empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._empty_label.setStyleSheet("color:#333333; font-size:16px;")
        self._empty_label.setVisible(False)
        root.addWidget(self._empty_label)

        self._set_hours(6)

    # ------------------------------------------------------------------ public

    def refresh(self) -> None:
        self._draw_chart()

    def update_config(self, cfg: dict) -> None:
        self._cfg = cfg
        self._draw_chart()

    # ------------------------------------------------------------------ private

    def _set_hours(self, hours: int) -> None:
        self._hours = hours
        for h, btn in self._tab_btns.items():
            btn.setStyleSheet(_TAB_ACTIVE if h == hours else _TAB_BASE)
        self._draw_chart()

    def _threshold_color(self, value: float) -> str:
        return config.glucose_color(int(value), self._cfg)

    def _draw_chart(self) -> None:
        self._plot.clear()
        readings = glucose_storage.get_range(self._hours)

        if not readings:
            self._empty_label.setVisible(True)
            self._plot.setVisible(False)
            return

        self._empty_label.setVisible(False)
        self._plot.setVisible(True)

        timestamps = np.array([r["timestamp"] for r in readings], dtype=float)
        values = np.array([r["value"] for r in readings], dtype=float)

        # Configure X-axis time labels
        now = time.time()
        start = now - self._hours * 3600
        self._plot.setXRange(start, now, padding=0.02)
        self._set_time_axis(start, now)

        # Draw threshold reference lines
        t = self._cfg["thresholds"]
        c = self._cfg["colors"]
        for level, color in [
            (t["urgent_low"], c["urgent_low"]),
            (t["warning_low"], c["warning_low"]),
            (t["warning_high"], c["warning_high"]),
        ]:
            line = pg.InfiniteLine(
                pos=level,
                angle=0,
                pen=pg.mkPen(color=color, width=1, style=Qt.PenStyle.DashLine),
                label=str(level),
                labelOpts={"color": color, "position": 0.02, "fill": None},
            )
            self._plot.addItem(line)

        # Draw colored line segments between consecutive readings
        for i in range(len(timestamps) - 1):
            x0, y0 = timestamps[i], values[i]
            x1, y1 = timestamps[i + 1], values[i + 1]
            mid_y = (y0 + y1) / 2
            color = self._threshold_color(mid_y)
            pen = pg.mkPen(color=color, width=2.5)
            self._plot.plot([x0, x1], [y0, y1], pen=pen)

        # Current reading dot
        if len(timestamps) > 0:
            last_color = self._threshold_color(values[-1])
            dot = pg.ScatterPlotItem(
                x=[timestamps[-1]], y=[values[-1]],
                size=12, pen=pg.mkPen(None),
                brush=pg.mkBrush(last_color),
            )
            self._plot.addItem(dot)

    def _set_time_axis(self, start: float, end: float) -> None:
        axis = self._plot.getAxis("bottom")
        total = end - start
        if total <= 6 * 3600:
            step = 3600  # hourly
            fmt = "%-I%p"
        elif total <= 24 * 3600:
            step = 3 * 3600
            fmt = "%-I%p"
        else:
            step = 6 * 3600
            fmt = "%-I%p %-d"

        ticks = []
        t = (int(start / step) + 1) * step
        while t <= end:
            label = datetime.fromtimestamp(t).strftime(fmt).lower()
            ticks.append((t, label))
            t += step
        axis.setTicks([ticks])
