from PyQt6.QtCore import Qt, QPoint, pyqtSignal
from PyQt6.QtWidgets import QWidget, QStackedWidget

import config
from services import glucose_storage
from services.glucose_service import GlucoseService
from ui.glucose_display import GlucoseDisplay
from ui.chart_display import ChartDisplay
from ui.settings_menu import SettingsMenu

_PAGE_GLUCOSE = 0
_PAGE_CHART = 1
_SWIPE_THRESHOLD = 80   # px horizontal delta to trigger page switch
_SWIPE_RATIO = 1.5      # horizontal must be > 1.5x vertical


class MainWindow(QWidget):
    """
    Embeddable widget that hosts the live glucose display and chart.
    The parent (App in main.py) manages fullscreen and window chrome.
    """
    wizard_requested = pyqtSignal()

    def __init__(self, cfg: dict, parent=None):
        super().__init__(parent)
        self._cfg = cfg
        self._swipe_start: QPoint | None = None
        self._settings_open = False
        self._setup_ui()
        self._setup_service()

    # ------------------------------------------------------------------ setup

    def _setup_ui(self) -> None:
        from PyQt6.QtWidgets import QVBoxLayout
        self.setStyleSheet("background-color: #000000;")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._stack = QStackedWidget()
        layout.addWidget(self._stack)

        self._glucose_display = GlucoseDisplay(self._cfg)
        self._glucose_display.settings_requested.connect(self._open_settings)

        self._chart_display = ChartDisplay(self._cfg)
        self._chart_display.back_requested.connect(lambda: self._switch_page(_PAGE_GLUCOSE))

        self._stack.addWidget(self._glucose_display)   # 0
        self._stack.addWidget(self._chart_display)     # 1
        self._stack.setCurrentIndex(_PAGE_GLUCOSE)

        # Settings menu is a floating overlay — parented to self
        self._settings = SettingsMenu(self._cfg, parent=self)
        self._settings.config_updated.connect(self._on_config_updated)
        self._settings.wizard_requested.connect(self.wizard_requested)
        self._settings.closed.connect(lambda: setattr(self, "_settings_open", False))

    def _setup_service(self) -> None:
        self._service = GlucoseService(self._cfg)
        self._service.glucose_updated.connect(self._on_glucose)
        self._service.error.connect(self._glucose_display.show_error)
        self._service.start()

        # Show any cached reading immediately
        latest = glucose_storage.latest()
        if latest:
            self._on_glucose(latest["value"], latest["trend"] or "Flat", latest["timestamp"])

    # ------------------------------------------------------------------ glucose

    def _on_glucose(self, value: int, trend: str, timestamp: int) -> None:
        self._glucose_display.update_reading(value, trend, timestamp)
        if self._stack.currentIndex() == _PAGE_CHART:
            self._chart_display.refresh()

    # ------------------------------------------------------------------ config

    def _on_config_updated(self, cfg: dict) -> None:
        self._cfg = cfg
        self._glucose_display.update_config(cfg)
        self._chart_display.update_config(cfg)
        self._service.update_config(cfg)

    def reload_config(self, cfg: dict) -> None:
        """Called by App when returning from the wizard."""
        self._on_config_updated(cfg)
        if not self._service.isRunning():
            self._service.start()

    # ------------------------------------------------------------------ navigation

    def _switch_page(self, page: int) -> None:
        if page == _PAGE_CHART:
            self._chart_display.refresh()
        self._stack.setCurrentIndex(page)

    def _open_settings(self) -> None:
        if not self._settings_open:
            self._settings_open = True
            self._settings.show_menu()

    # ------------------------------------------------------------------ swipe

    def mousePressEvent(self, event) -> None:
        if not self._settings_open:
            self._swipe_start = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if self._swipe_start is not None and not self._settings_open:
            delta = event.position().toPoint() - self._swipe_start
            dx, dy = delta.x(), delta.y()
            if abs(dx) >= _SWIPE_THRESHOLD and abs(dx) > abs(dy) * _SWIPE_RATIO:
                current = self._stack.currentIndex()
                if dx < 0 and current == _PAGE_GLUCOSE:
                    self._switch_page(_PAGE_CHART)
                elif dx > 0 and current == _PAGE_CHART:
                    self._switch_page(_PAGE_GLUCOSE)
        self._swipe_start = None
        super().mouseReleaseEvent(event)

    # ------------------------------------------------------------------ cleanup

    def shutdown(self) -> None:
        self._service.stop()
