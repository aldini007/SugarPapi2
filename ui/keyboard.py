from PyQt6.QtCore import pyqtSignal, Qt
from PyQt6.QtWidgets import QWidget, QGridLayout, QPushButton, QVBoxLayout, QHBoxLayout, QSizePolicy

ROWS = [
    ["q", "w", "e", "r", "t", "y", "u", "i", "o", "p"],
    ["a", "s", "d", "f", "g", "h", "j", "k", "l"],
    ["⇧", "z", "x", "c", "v", "b", "n", "m", "⌫"],
    ["123", " ", "Done"],
]

NUM_ROWS = [
    ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"],
    ["-", "/", ":", ";", "(", ")", "$", "&", "@", "\""],
    [".", ",", "?", "!", "'", "⌫"],
    ["ABC", " ", "Done"],
]

_BTN_STYLE = """
    QPushButton {{
        background-color: #1e1e1e;
        color: #ffffff;
        border: 1px solid #333333;
        border-radius: 6px;
        font-size: {size}px;
        padding: 4px;
    }}
    QPushButton:pressed {{
        background-color: #3a3a3a;
    }}
"""


class OnScreenKeyboard(QWidget):
    text_changed = pyqtSignal(str)   # emitted on every keystroke
    submitted = pyqtSignal(str)      # emitted when "Done" is tapped

    def __init__(self, initial: str = "", parent=None):
        super().__init__(parent)
        self._text = initial
        self._caps = False
        self._mode = "alpha"  # "alpha" or "num"
        self._setup_ui()

    def _setup_ui(self):
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(4, 4, 4, 4)
        self._layout.setSpacing(4)
        self._grid = QGridLayout()
        self._grid.setSpacing(4)
        self._layout.addLayout(self._grid)
        self._build_keys(ROWS)

    def _clear_grid(self):
        while self._grid.count():
            item = self._grid.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _build_keys(self, rows: list[list[str]]):
        self._clear_grid()
        for row_idx, row in enumerate(rows):
            col_offset = 0
            if row_idx == 1:
                col_offset = 1  # indent middle row slightly
            for col_idx, key in enumerate(row):
                btn = QPushButton(self._display(key))
                btn.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

                if key in ("Done",):
                    font_size = 16
                    btn.setStyleSheet(_BTN_STYLE.format(size=font_size) +
                                      "QPushButton { background-color: #0066cc; }")
                elif key in ("⇧", "⌫", "123", "ABC"):
                    font_size = 16
                    btn.setStyleSheet(_BTN_STYLE.format(size=font_size) +
                                      "QPushButton { background-color: #2a2a2a; }")
                elif key == " ":
                    font_size = 14
                    btn.setStyleSheet(_BTN_STYLE.format(size=font_size))
                else:
                    font_size = 18
                    btn.setStyleSheet(_BTN_STYLE.format(size=font_size))

                span = 2 if key == " " else 1
                self._grid.addWidget(btn, row_idx, col_offset + col_idx, 1, span)
                btn.clicked.connect(lambda _, k=key: self._key_pressed(k))

    def _display(self, key: str) -> str:
        if key == " ":
            return "space"
        if self._caps and len(key) == 1 and key.isalpha():
            return key.upper()
        return key

    def _key_pressed(self, key: str) -> None:
        if key == "⌫":
            self._text = self._text[:-1]
        elif key == "⇧":
            self._caps = not self._caps
            self._build_keys(ROWS)
            return
        elif key == "123":
            self._mode = "num"
            self._build_keys(NUM_ROWS)
            return
        elif key == "ABC":
            self._mode = "alpha"
            self._build_keys(ROWS)
            return
        elif key == "Done":
            self.submitted.emit(self._text)
            return
        elif key == " ":
            self._text += " "
        else:
            char = key.upper() if (self._caps and key.isalpha()) else key
            self._text += char
            if self._caps:
                self._caps = False
                self._build_keys(ROWS)
                return

        self.text_changed.emit(self._text)

    def get_text(self) -> str:
        return self._text

    def set_text(self, text: str) -> None:
        self._text = text
        self.text_changed.emit(self._text)
