"""Cadastro de atendentes e distribuição de empresas."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QInputDialog, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout

from ..models import Attendant
from ..repository import Repository
from ..validators import ValidationError
from .widgets import Page, button, confirm, label, row, warn


class AttendantsPage(Page):
    def __init__(self, repo: Repository):
        super().__init__("Atendentes", "Cadastre as pessoas. A divisão das empresas fica em Gerenciar equipes.")
        self.repo = repo
        columns = QHBoxLayout()
        left, right = QVBoxLayout(), QVBoxLayout()

        self.people = QListWidget()
        self.people.currentItemChanged.connect(lambda *_: self._show_companies())
        left.addWidget(self.people)
        left.addLayout(row(button("Adicionar", self.add, "primary"), button("Renomear", self.rename),
                           button("Excluir", self.delete, "danger")))

        self.heading = label("", "muted")
        right.addWidget(self.heading)
        self.companies = QListWidget()
        self.companies.setWordWrap(True)
        self.companies.setSelectionMode(QListWidget.NoSelection)
        right.addWidget(self.companies)

        columns.addLayout(left, 2)
        columns.addLayout(right, 3)
        self.body.addLayout(columns, 1)

    def _current_id(self) -> int | None:
        item = self.people.currentItem()
        return item.data(Qt.UserRole) if item else None

    def refresh(self, select: int | None = None) -> None:
        select = select or self._current_id()
        self.people.blockSignals(True)
        self.people.clear()
        for person in self.repo.attendants():
            item = QListWidgetItem(person.name)
            item.setData(Qt.UserRole, person.id)
            self.people.addItem(item)
            if person.id == select:
                self.people.setCurrentItem(item)
        if not self.people.currentItem() and self.people.count():
            self.people.setCurrentRow(0)
        self.people.blockSignals(False)
        self._show_companies()

    def _show_companies(self) -> None:
        person = self._current_id()
        self.companies.clear()
        if person is None:
            self.heading.setText("Adicione um atendente.")
            return
        self.heading.setText(f"Equipes de {self.people.currentItem().text()}")
        companies = self.repo.companies()
        for team in self.repo.teams():
            if person in team.members:
                names = ", ".join(c.name for c in companies if c.id in team.members[person])
                self.companies.addItem(f"{team.name}\n{names or 'nenhuma empresa'}")

    def _ask_name(self, attendant: Attendant) -> None:
        text = attendant.name
        while True:  # mantém o que foi digitado se houver erro
            text, ok = QInputDialog.getText(self, "Atendente", "Nome:", QLineEdit.Normal, text)
            if not ok:
                return
            try:
                new_id = self.repo.save_attendant(Attendant(attendant.id, text))
                return self.refresh(new_id)
            except ValidationError as error:
                warn(self, str(error))

    def add(self) -> None:
        self._ask_name(Attendant(None, ""))

    def rename(self) -> None:
        if (person := self._current_id()) is not None:
            self._ask_name(Attendant(person, self.people.currentItem().text()))

    def delete(self) -> None:
        person = self._current_id()
        if person is None:
            return
        name = self.people.currentItem().text()
        teams = [t.name for t in self.repo.teams() if person in t.members]
        extra = "\n\nEstas equipes também serão excluídas:\n" + "\n".join(teams) if teams else ""
        if confirm(self, "Excluir atendente", f"Excluir {name}? As empresas continuam cadastradas.{extra}"):
            self.repo.delete_attendant(person)
            self.people.clear()
            self.refresh()
