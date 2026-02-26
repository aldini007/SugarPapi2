from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QProgressBar, QScrollArea, QFrame,
)

import config
from services.update_service import UpdateCheckWorker, UpdateDownloadWorker

_BTN = """
    QPushButton {
        background-color: #1e1e1e; color: #ffffff;
        border: 1px solid #444; border-radius: 8px;
        font-size: 16px; padding: 10px 20px;
    }
    QPushButton:pressed { background-color: #333; }
    QPushButton:disabled { color: #555; border-color: #333; }
"""
_BTN_PRIMARY = _BTN + "QPushButton { background-color: #0066cc; border-color: #0066cc; }"


class UpdatePanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._check_worker = None
        self._dl_worker = None
        self._new_version = ""
        self._setup_ui()

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        title = QLabel("Software Update")
        title.setStyleSheet("color:#ffffff; font-size:20px; font-weight:bold;")
        root.addWidget(title)

        self._installed_lbl = QLabel(f"Installed: v{config.get_version()}")
        self._installed_lbl.setStyleSheet("color:#aaaaaa; font-size:15px;")
        root.addWidget(self._installed_lbl)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color:#333;")
        root.addWidget(sep)

        self._status_lbl = QLabel("")
        self._status_lbl.setStyleSheet("color:#aaaaaa; font-size:14px;")
        self._status_lbl.setWordWrap(True)
        root.addWidget(self._status_lbl)

        # Release notes area (hidden until update found)
        self._notes_label = QLabel("Release Notes")
        self._notes_label.setStyleSheet("color:#aaaaaa; font-size:13px;")
        self._notes_label.setVisible(False)
        root.addWidget(self._notes_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: 1px solid #333; background: #111; border-radius:6px; }")
        scroll.setVisible(False)
        self._notes_body = QLabel("")
        self._notes_body.setStyleSheet("color:#cccccc; font-size:13px; padding:8px;")
        self._notes_body.setWordWrap(True)
        self._notes_body.setAlignment(Qt.AlignmentFlag.AlignTop)
        scroll.setWidget(self._notes_body)
        scroll.setFixedHeight(120)
        self._notes_scroll = scroll
        root.addWidget(scroll)

        # Progress bar (hidden until download)
        self._progress = QProgressBar()
        self._progress.setRange(0, 100)
        self._progress.setValue(0)
        self._progress.setVisible(False)
        self._progress.setStyleSheet("""
            QProgressBar { background:#1a1a1a; border:1px solid #333; border-radius:6px; height:16px; }
            QProgressBar::chunk { background:#0066cc; border-radius:6px; }
        """)
        root.addWidget(self._progress)

        root.addStretch()

        # Buttons
        btn_row = QHBoxLayout()
        self._check_btn = QPushButton("Check for Updates")
        self._check_btn.setStyleSheet(_BTN_PRIMARY)
        self._check_btn.clicked.connect(self._check)
        btn_row.addWidget(self._check_btn)

        self._update_btn = QPushButton("Update Now")
        self._update_btn.setStyleSheet(_BTN_PRIMARY)
        self._update_btn.setVisible(False)
        self._update_btn.clicked.connect(self._download)
        btn_row.addWidget(self._update_btn)
        root.addLayout(btn_row)

    # ------------------------------------------------------------------ actions

    def _check(self):
        self._check_btn.setEnabled(False)
        self._update_btn.setVisible(False)
        self._notes_label.setVisible(False)
        self._notes_scroll.setVisible(False)
        self._progress.setVisible(False)
        self._set_status("Checking for updates…", "#aaaaaa")

        self._check_worker = UpdateCheckWorker()
        self._check_worker.update_available.connect(self._on_update_available)
        self._check_worker.up_to_date.connect(self._on_up_to_date)
        self._check_worker.error.connect(self._on_check_error)
        self._check_worker.finished.connect(lambda: self._check_btn.setEnabled(True))
        self._check_worker.start()

    def _on_update_available(self, version: str, notes: str):
        self._new_version = version
        self._set_status(f"Update available: v{version}", "#00cc44")
        self._notes_body.setText(notes)
        self._notes_label.setVisible(True)
        self._notes_scroll.setVisible(True)
        self._update_btn.setVisible(True)

    def _on_up_to_date(self, version: str):
        self._set_status(f"✓ You're on the latest version (v{version})", "#00cc44")

    def _on_check_error(self, msg: str):
        self._set_status(f"✗ {msg}", "#ff6666")

    def _download(self):
        self._update_btn.setEnabled(False)
        self._check_btn.setEnabled(False)
        self._progress.setValue(0)
        self._progress.setVisible(True)
        self._set_status(f"Downloading v{self._new_version}…", "#aaaaaa")

        self._dl_worker = UpdateDownloadWorker()
        self._dl_worker.progress.connect(self._progress.setValue)
        self._dl_worker.complete.connect(self._on_download_complete)
        self._dl_worker.error.connect(self._on_download_error)
        self._dl_worker.start()

    def _on_download_complete(self):
        self._progress.setValue(100)
        self._set_status("Update applied! Restarting…", "#00cc44")

    def _on_download_error(self, msg: str):
        self._set_status(f"✗ {msg}", "#ff6666")
        self._update_btn.setEnabled(True)
        self._check_btn.setEnabled(True)

    def _set_status(self, text: str, color: str):
        self._status_lbl.setText(text)
        self._status_lbl.setStyleSheet(f"color:{color}; font-size:14px;")
