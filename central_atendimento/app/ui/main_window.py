from PySide6.QtCore import QPropertyAnimation
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFrame, QGraphicsOpacityEffect, QHBoxLayout,
                               QMainWindow, QStackedWidget, QVBoxLayout, QWidget)

from ..repository import Repository
from . import theme as theme_module
from .attendants import AttendantsPage
from .companies import CompaniesPage
from .dashboard import DashboardPage
from .history import HistoryPage
from .icons import make_icon
from .settings import SettingsPage
from .teams import TeamsPage
from .theme import MODE_NAMES, ThemeManager
from .widgets import button, label


class MainWindow(QMainWindow):
    def __init__(self, repo: Repository, theme: ThemeManager | None = None):
        super().__init__()
        self.setWindowTitle("Central de Atendimento")
        self.resize(1120, 780)
        self.setMinimumSize(900, 680)
        self.theme = theme or ThemeManager(QApplication.instance(), repo)

        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(214)
        menu = QVBoxLayout(sidebar)
        menu.setContentsMargins(12, 18, 12, 14)
        menu.setSpacing(4)
        menu.addWidget(label("Central de\nAtendimento", "brand"))

        self.pages = QStackedWidget()
        self.dashboard = DashboardPage(repo)
        self.nav = QButtonGroup(self)
        entries = [("Equipe de hoje", "dashboard", self.dashboard),
                   ("Gerenciar equipes", "team", TeamsPage(repo)),
                   ("Atendentes", "person", AttendantsPage(repo)),
                   ("Empresas", "building", CompaniesPage(repo)),
                   ("Histórico", "history", HistoryPage(repo)),
                   ("Configurações", "settings", SettingsPage(repo, self.theme))]
        self.icon_names = []
        for index, (name, icon, page) in enumerate(entries):
            self.pages.addWidget(page)
            item = button(name, lambda i=index: self.show_page(i))
            item.setCheckable(True)
            item.setToolTip(f"Ctrl+{index + 1}")
            self.nav.addButton(item, index)
            self.icon_names.append(icon)
            menu.addWidget(item)
            QShortcut(QKeySequence(f"Ctrl+{index + 1}"), self, lambda i=index: self.show_page(i))
        menu.addStretch()
        self.theme_button = button("", self.theme.cycle)
        menu.addWidget(self.theme_button)
        for keys in ("Ctrl+Return", "Ctrl+Enter"):
            QShortcut(QKeySequence(keys), self, self._shortcut_start)

        central = QWidget()
        layout = QHBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(sidebar)
        layout.addWidget(self.pages, 1)
        self.setCentralWidget(central)

        self.theme.changed.connect(lambda _name: self._restyle())
        self._restyle()
        self.show_page(0)

    def _restyle(self) -> None:
        colors = theme_module.colors()
        for index, icon in enumerate(self.icon_names):
            self.nav.button(index).setIcon(make_icon(icon, colors["muted"]))
        self.theme_button.setIcon(make_icon("theme", colors["muted"]))
        self.theme_button.setText(f"Tema: {MODE_NAMES[self.theme.mode()]}")
        self.theme_button.setToolTip("Alterna entre automático, escuro e claro")
        self.dashboard.restyle()

    def show_page(self, index: int) -> None:
        self.nav.button(index).setChecked(True)
        self.pages.setCurrentIndex(index)
        page = self.pages.currentWidget()
        if not (page is self.dashboard and self.dashboard.running):
            page.refresh()
        self._fade(page)

    def _fade(self, page: QWidget) -> None:
        """Transição suave de 160 ms. Sem animação no modo sem tela (testes e capturas)."""
        if QGuiApplication.platformName() == "offscreen":
            return
        effect = QGraphicsOpacityEffect(page)
        page.setGraphicsEffect(effect)
        animation = QPropertyAnimation(effect, b"opacity", page)
        animation.setDuration(160)
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.finished.connect(lambda: page.setGraphicsEffect(None))
        animation.start(QPropertyAnimation.DeleteWhenStopped)

    def _shortcut_start(self) -> None:
        if self.pages.currentWidget() is self.dashboard:
            self.dashboard.start_session()
