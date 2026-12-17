"""Temas claro e escuro. Toda a aparência sai das paletas abaixo."""
import atexit
import shutil
import tempfile
from pathlib import Path
from string import Template

from PySide6.QtCore import QObject, QPointF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPalette, QPen, QPixmap
from PySide6.QtWidgets import QApplication

PALETTES = {
    "dark": dict(bg="#10141D", bg2="#181F2B", card="#202A38", accent="#3478F6", accentHover="#4A87F8",
                 accentDim="#27407A", accentSoft="#243B66", text="#F1F5F9", muted="#94A3B8", muted2="#64748B",
                 border="#2C3748", input="#181F2B", hover="#232E3F", danger="#F87171", ok="#34D399"),
    "light": dict(bg="#F3F5F9", bg2="#FFFFFF", card="#FFFFFF", accent="#3478F6", accentHover="#2563EB",
                  accentDim="#A9C4F9", accentSoft="#E3EDFE", text="#0F172A", muted="#64748B", muted2="#94A3B8",
                  border="#E2E8F0", input="#FFFFFF", hover="#EEF2F8", danger="#DC2626", ok="#059669"),
}
MODE_NAMES = {"auto": "Automático", "dark": "Escuro", "light": "Claro"}
_current: dict = {"name": "light", **PALETTES["light"]}


def colors() -> dict:
    """Cores do tema em uso (para HTML e ícones)."""
    return _current


QSS = Template("""
QMainWindow, QDialog, #page { background: $bg; }
QLabel { color: $text; background: transparent; }
QToolTip { background: $card; color: $text; border: 1px solid $border; padding: 4px 6px; }

QCheckBox { background: transparent; color: $text; spacing: 9px; }
QCheckBox:disabled { color: $muted2; }
QCheckBox::indicator, QAbstractItemView::indicator { width: 18px; height: 18px; border-radius: 5px;
    border: 1px solid $muted2; background: transparent; }
QCheckBox::indicator:hover { border-color: $accent; }
QCheckBox::indicator:checked, QAbstractItemView::indicator:checked { background: $accent;
    border-color: $accent; image: url($check); }
QCheckBox::indicator:disabled { border-color: $border; }

#sidebar { background: $bg2; border-right: 1px solid $border; }
#brand { color: $text; font-size: 17px; font-weight: 700; padding: 6px 8px 18px 8px; }
#sidebar QPushButton { color: $muted; background: transparent; border: none; border-radius: 10px;
    text-align: left; padding: 10px 14px; }
#sidebar QPushButton:hover { background: $hover; color: $text; }
#sidebar QPushButton:checked { background: $accent; color: white; font-weight: 600; }

#title { font-size: 24px; font-weight: 700; }
#muted { color: $muted; }
#warn { color: $danger; font-weight: 600; }
#card { background: $card; border: 1px solid $border; border-radius: 14px; }
#cardTitle { font-size: 13px; font-weight: 700; color: $accent; }
#statValue { font-size: 24px; font-weight: 700; color: $accent; }
#statText { font-size: 15px; font-weight: 700; color: $accent; padding: 5px 0; }

QPushButton { background: $card; color: $text; border: 1px solid $border; border-radius: 10px; padding: 8px 14px; }
QPushButton:hover { border-color: $accent; }
QPushButton:disabled { color: $muted2; background: $bg2; border-color: $border; }
QPushButton#primary { background: $accent; color: white; border: none; font-weight: 600; }
QPushButton#primary:hover { background: $accentHover; }
QPushButton#primary:disabled { background: $accentDim; color: white; }
QPushButton#start { background: $accent; color: white; border: none; border-radius: 12px;
    font-size: 15px; font-weight: 700; padding: 14px 30px; }
QPushButton#start:hover { background: $accentHover; }
QPushButton#start:disabled { background: $accentDim; color: #DCE6FB; }
QPushButton#danger { color: $danger; }
QPushButton#person { text-align: left; padding: 9px 16px; border-radius: 10px; border: 2px solid $border;
    font-weight: 600; }
QPushButton#person:checked { border-color: $accent; background: $accentSoft; }
QPushButton#segment { color: $muted; font-weight: 600; padding: 8px 16px; }
QPushButton#segment:hover:!checked { color: $text; border-color: $accent; }
QPushButton#segment:checked { background: $accent; border-color: $accent; color: white; }
QPushButton#segment:disabled:!checked { color: $muted2; }

QLineEdit, QPlainTextEdit, QTextBrowser { background: $input; color: $text; border: 1px solid $border;
    border-radius: 10px; padding: 7px; selection-background-color: $accent; selection-color: white; }
QLineEdit:focus, QPlainTextEdit:focus { border-color: $accent; }
QListWidget, QTreeWidget, QTableWidget { background: $card; color: $text; border: 1px solid $border;
    border-radius: 12px; outline: none; gridline-color: $border; }
QListWidget::item, QTreeWidget::item { padding: 7px; }
QListWidget::item:selected, QTreeWidget::item:selected, QTableWidget::item:selected {
    background: $accentSoft; color: $text; }
QHeaderView::section { background: $bg2; color: $muted; border: none; border-bottom: 1px solid $border;
    padding: 8px; font-weight: 600; }
QTableCornerButton::section { background: $bg2; border: none; }
QProgressBar { border: none; border-radius: 4px; background: $border; max-height: 8px; }
QProgressBar::chunk { background: $accent; border-radius: 4px; }
QTabWidget::pane { border: none; top: 4px; }
QTabBar::tab { background: transparent; color: $muted; padding: 6px 14px; border-bottom: 2px solid transparent; }
QTabBar::tab:selected { color: $accent; border-bottom-color: $accent; font-weight: 600; }
QTabBar::tab:hover:!selected { color: $text; }
QScrollArea { border: none; background: transparent; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: $border; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: $muted2; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: $border; border-radius: 4px; min-width: 30px; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
""")


def _write_check_icons(folder: Path) -> Path:
    """Marca de seleção usada pelas caixas (@2x para telas de alta resolução)."""
    for scale, name in ((1, "check.png"), (2, "check@2x.png")):
        pixmap = QPixmap(18 * scale, 18 * scale)
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor("white"), 2.2 * scale)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        painter.setPen(pen)
        painter.drawPolyline([QPointF(4.6 * scale, 9.6 * scale), QPointF(7.8 * scale, 12.8 * scale),
                              QPointF(13.4 * scale, 5.8 * scale)])
        painter.end()
        pixmap.save(str(folder / name))
    return folder / "check.png"


class ThemeManager(QObject):
    """Aplica o tema (claro, escuro ou o do sistema) e guarda a escolha."""

    changed = Signal(str)  # nome do tema efetivo: "dark" ou "light"

    def __init__(self, app: QApplication, repo=None):
        super().__init__(app)
        self.app, self.repo = app, repo
        self._folder = Path(tempfile.mkdtemp(prefix="central-ui-"))
        atexit.register(shutil.rmtree, self._folder, True)
        self._check = _write_check_icons(self._folder)
        app.setStyle("Fusion")
        font = QFont()
        font.setFamilies(["Segoe UI", "Inter", "Helvetica Neue", "DejaVu Sans"])
        font.setPointSize(10)
        app.setFont(font)
        hints = app.styleHints()
        if hasattr(hints, "colorSchemeChanged"):  # Qt 6.5+
            hints.colorSchemeChanged.connect(lambda _scheme: self.mode() == "auto" and self.apply())
        self.apply()

    def bind(self, repo) -> None:
        self.repo = repo
        self.apply()

    def mode(self) -> str:
        value = self.repo.setting("theme") if self.repo else "auto"
        return value if value in MODE_NAMES else "auto"

    def effective(self) -> str:
        mode = self.mode()
        if mode in ("dark", "light"):
            return mode
        scheme = getattr(self.app.styleHints(), "colorScheme", None)
        return "dark" if scheme and scheme() == Qt.ColorScheme.Dark else "light"

    def set_mode(self, mode: str) -> None:
        if mode in MODE_NAMES and self.repo:
            self.repo.set_setting("theme", mode)
            self.apply()

    def cycle(self) -> None:
        order = list(MODE_NAMES)
        self.set_mode(order[(order.index(self.mode()) + 1) % len(order)])

    def apply(self) -> None:
        name = self.effective()
        tokens = PALETTES[name]
        _current.clear()
        _current.update(tokens, name=name)
        palette = QPalette()
        roles = {
            QPalette.Window: "bg", QPalette.WindowText: "text", QPalette.Base: "input",
            QPalette.AlternateBase: "bg2", QPalette.Text: "text", QPalette.Button: "card",
            QPalette.ButtonText: "text", QPalette.ToolTipBase: "card", QPalette.ToolTipText: "text",
            QPalette.PlaceholderText: "muted2", QPalette.Highlight: "accent", QPalette.Link: "accent",
        }
        for role, token in roles.items():
            palette.setColor(role, QColor(tokens[token]))
        palette.setColor(QPalette.HighlightedText, QColor("white"))
        for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
            palette.setColor(QPalette.Disabled, role, QColor(tokens["muted2"]))
        self.app.setPalette(palette)
        self.app.setStyleSheet(QSS.substitute(tokens, check=self._check.as_posix()))
        self.changed.emit(name)
