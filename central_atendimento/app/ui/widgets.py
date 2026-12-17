from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QMessageBox, QPushButton, QVBoxLayout, QWidget


class Page(QWidget):
    """Base das telas: título, subtítulo e área de conteúdo."""

    def __init__(self, title: str, subtitle: str):
        super().__init__()
        self.setObjectName("page")
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(28, 22, 28, 22)
        self.body.setSpacing(12)
        self.body.addWidget(label(title, "title"))
        self.body.addWidget(label(subtitle, "muted"))

    def refresh(self) -> None:
        pass


def label(text: str, name: str = "") -> QLabel:
    widget = QLabel(text)
    widget.setObjectName(name)
    widget.setWordWrap(True)
    return widget


def button(text: str, on_click, name: str = "", icon=None) -> QPushButton:
    widget = QPushButton(text)
    widget.setObjectName(name)
    widget.setCursor(Qt.PointingHandCursor)
    if icon is not None:
        widget.setIcon(icon)
        widget.setIconSize(QSize(18, 18))
    widget.clicked.connect(lambda _checked=False: on_click())
    return widget


def row(*widgets, stretch: bool = True) -> QHBoxLayout:
    layout = QHBoxLayout()
    layout.setSpacing(10)
    for widget in widgets:
        layout.addWidget(widget)
    if stretch:
        layout.addStretch()
    return layout


class StatCard(QFrame):
    def __init__(self, caption: str, small: bool = False):
        super().__init__()
        self.setObjectName("card")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 9, 16, 9)
        layout.setSpacing(0)
        self.value = label("0", "statText" if small else "statValue")
        layout.addWidget(self.value)
        layout.addWidget(label(caption, "muted"))


def confirm(parent: QWidget, title: str, text: str) -> bool:
    return QMessageBox.question(parent, title, text, QMessageBox.Yes | QMessageBox.No,
                                QMessageBox.No) == QMessageBox.Yes


def warn(parent: QWidget, text: str) -> None:
    QMessageBox.warning(parent, "Atenção", text)
