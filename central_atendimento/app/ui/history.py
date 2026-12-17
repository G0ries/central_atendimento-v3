from datetime import datetime

from PySide6.QtWidgets import QTreeWidget, QTreeWidgetItem

from ..planner import MODES
from ..repository import Repository
from .widgets import Page, button, confirm, row


class HistoryPage(Page):
    def __init__(self, repo: Repository):
        super().__init__("Histórico", "Últimas execuções. Passe o mouse sobre uma linha para ver as empresas.")
        self.repo = repo
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Data e hora", "Atendentes", "Empresas", "Abas", "Resultado", "Configuração", "Modo"])
        self.tree.setRootIsDecorated(False)
        for column, width in enumerate((140, 220, 80, 60, 100)):
            self.tree.setColumnWidth(column, width)
        self.body.addWidget(self.tree, 1)
        self.body.addLayout(row(button("Limpar histórico", self.clear, "danger")))

    def refresh(self) -> None:
        self.tree.clear()
        for entry in self.repo.history():
            when = datetime.fromisoformat(entry["started_at"]).strftime("%d/%m/%Y %H:%M")
            item = QTreeWidgetItem([when, ", ".join(entry["attendants"]), str(len(entry["companies"])),
                                    f"{entry['opened']}/{entry['planned']}", entry["status"], entry["team"],
                                    MODES.get(entry["mode"], "—")])
            for column in range(7):
                item.setToolTip(column, "\n".join(entry["companies"]))
            self.tree.addTopLevelItem(item)

    def clear(self) -> None:
        if confirm(self, "Limpar histórico", "Apagar todo o histórico?"):
            self.repo.clear_history()
            self.refresh()
