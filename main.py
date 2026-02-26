import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt6.QtWidgets import QApplication, QStackedWidget, QMainWindow
from PyQt6.QtCore import Qt

import config
from services import glucose_storage
from ui.wizard import SetupWizard
from ui.main_window import MainWindow


class App(QMainWindow):
    """
    Top-level window.  Hosts a QStackedWidget that switches between:
      - SetupWizard  (index 0, first-run only)
      - MainWindow   (index 1, the live glucose display)
    """

    def __init__(self, cfg: dict):
        super().__init__()
        self._cfg = cfg
        self.setStyleSheet("background-color: #000000;")
        self.showFullScreen()

        self._stack = QStackedWidget()
        self.setCentralWidget(self._stack)

        # Pre-build both views
        self._wizard = SetupWizard(self._cfg)
        self._wizard.finished.connect(self._on_wizard_done)
        self._stack.addWidget(self._wizard)   # index 0

        self._main = MainWindow(self._cfg)
        self._main.wizard_requested.connect(self._on_wizard_requested)
        self._stack.addWidget(self._main)     # index 1

        # Route to appropriate start screen
        if cfg.get("setup_complete", False):
            self._stack.setCurrentIndex(1)
        else:
            self._stack.setCurrentIndex(0)

    def _on_wizard_done(self) -> None:
        self._cfg = config.load()
        self._main.reload_config(self._cfg)
        self._stack.setCurrentIndex(1)

    def _on_wizard_requested(self) -> None:
        self._cfg["setup_complete"] = False
        config.save(self._cfg)
        # Replace wizard with a fresh one so it starts from step 1
        old = self._stack.widget(0)
        self._stack.removeWidget(old)
        old.deleteLater()
        self._wizard = SetupWizard(self._cfg)
        self._wizard.finished.connect(self._on_wizard_done)
        self._stack.insertWidget(0, self._wizard)
        self._stack.setCurrentIndex(0)

    def closeEvent(self, event) -> None:
        self._main.shutdown()
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("SugarPapi")

    glucose_storage.init_db()
    cfg = config.load()

    window = App(cfg)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
