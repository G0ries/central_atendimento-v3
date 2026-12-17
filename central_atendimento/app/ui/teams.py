"""Gerenciar equipes: composição e distribuição de empresas."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QHeaderView, QLineEdit, QListWidget, QListWidgetItem,
                               QTableWidget, QTableWidgetItem, QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from ..models import Company, Team
from ..repository import Repository
from ..validators import ValidationError
from .companies import CompanyDialog
from .widgets import Page, button, confirm, label, row, warn


class TeamDialog(QDialog):
    """Tabela empresas x atendentes: marque quem atende cada empresa."""

    def __init__(self, repo: Repository, team: Team, parent=None):
        super().__init__(parent)
        self.repo, self.team = repo, team
        # guarda as marcações mesmo se a pessoa for desmarcada e marcada de novo
        self.distribution = {a: set(ids) for a, ids in team.members.items()}
        self.setWindowTitle("Editar equipe" if team.id else "Nova equipe")
        self.resize(760, 700)
        layout = QVBoxLayout(self)

        layout.addWidget(label("Nome da configuração", "muted"))
        self.name = QLineEdit(team.name)
        self.name.setPlaceholderText("Ex.: Equipe Sérgio + Alexandre")
        layout.addWidget(self.name)

        self.count = label("", "muted")
        layout.addWidget(self.count)
        self.people = QListWidget()
        self.people.setFlow(QListWidget.LeftToRight)
        self.people.setWrapping(True)
        self.people.setResizeMode(QListWidget.Adjust)
        self.people.setMaximumHeight(90)
        self.names = {}
        for person in repo.attendants():
            self.names[person.id] = person.name
            item = QListWidgetItem(person.name)
            item.setData(Qt.UserRole, person.id)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if person.id in team.members else Qt.Unchecked)
            self.people.addItem(item)
        self.people.itemChanged.connect(lambda _item: self._build())
        layout.addWidget(self.people)

        self.table = QTableWidget()
        self.table.setSelectionMode(QTableWidget.NoSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.itemChanged.connect(self._changed)
        self.table.cellClicked.connect(self._clicked)
        layout.addWidget(self.table, 1)
        self.unassigned = label("", "muted")
        layout.addWidget(self.unassigned)
        layout.addLayout(row(button("Nova empresa…", self._new_company)))

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Salvar equipe")
        buttons.button(QDialogButtonBox.Save).setObjectName("primary")
        buttons.button(QDialogButtonBox.Cancel).setText("Cancelar")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self._build()

    def member_ids(self) -> list[int]:
        items = (self.people.item(i) for i in range(self.people.count()))
        return [i.data(Qt.UserRole) for i in items if i.checkState() == Qt.Checked]

    def _build(self) -> None:
        members, self.companies = self.member_ids(), self.repo.companies()
        self.table.blockSignals(True)
        self.table.clear()
        self.table.setRowCount(len(self.companies))
        self.table.setColumnCount(len(members))
        self.table.setVerticalHeaderLabels([c.name for c in self.companies])
        for column, person in enumerate(members):
            marked = self.distribution.setdefault(person, set())
            for line, company in enumerate(self.companies):
                item = QTableWidgetItem("atende" if company.id in marked else "")
                item.setFlags(Qt.ItemIsEnabled)  # quem alterna é _clicked, uma vez só
                item.setData(Qt.UserRole, (person, company.id))
                item.setCheckState(Qt.Checked if company.id in marked else Qt.Unchecked)
                self.table.setItem(line, column, item)
        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.Stretch if len(members) <= 4 else QHeaderView.Interactive)
        self.table.blockSignals(False)
        self._update_counts()

    def _clicked(self, line: int, column: int) -> None:
        """Clique em qualquer ponto da célula alterna a marcação."""
        item = self.table.item(line, column)
        item.setCheckState(Qt.Unchecked if item.checkState() == Qt.Checked else Qt.Checked)

    def _changed(self, item: QTableWidgetItem) -> None:
        person, company = item.data(Qt.UserRole)
        checked = item.checkState() == Qt.Checked
        (self.distribution[person].add if checked else self.distribution[person].discard)(company)
        self.table.blockSignals(True)
        item.setText("atende" if checked else "")
        self.table.blockSignals(False)
        self._update_counts()

    def _update_counts(self) -> None:
        members = self.member_ids()
        self.count.setText(f"Atendentes participantes: {len(members)}")
        self.table.setHorizontalHeaderLabels(
            [f"{self.names[a]} ({len(self.distribution[a])})" for a in members])
        covered = set().union(*(self.distribution[a] for a in members)) if members else set()
        missing = [c.name for c in self.companies if c.id not in covered]
        self.unassigned.setText("Sem responsável nesta equipe: " + ", ".join(missing) if missing
                                else "Todas as empresas têm responsável.")

    def _new_company(self) -> None:
        if CompanyDialog(self.repo, Company(None, ""), self).exec():
            self._build()

    def data(self) -> Team:
        return Team(self.team.id, self.name.text(),
                    {a: set(self.distribution[a]) for a in self.member_ids()})

    def accept(self) -> None:
        try:
            self.repo.save_team(self.data())
        except ValidationError as error:
            warn(self, str(error))
            return
        super().accept()


class TeamsPage(Page):
    def __init__(self, repo: Repository):
        super().__init__("Gerenciar equipes", "Cada combinação de atendentes tem sua própria divisão.")
        self.repo = repo
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Equipe / atendente", "Empresas"])
        self.tree.setColumnWidth(0, 300)
        self.tree.setWordWrap(True)
        self.tree.itemDoubleClicked.connect(lambda *_: self.edit())
        self.body.addWidget(self.tree, 1)
        self.body.addLayout(row(
            button("Nova equipe", self.add, "primary"), button("Editar", self.edit),
            button("Duplicar", self.duplicate), button("Excluir", self.delete, "danger")))

    def refresh(self, select: int | None = None) -> None:
        select = select or self._current_id()
        self.tree.clear()
        people = {a.id: a.name for a in self.repo.attendants()}
        companies = self.repo.companies()
        for team in self.repo.teams():
            parent = QTreeWidgetItem([team.name, f"{len(team.members)} atendente(s)"])
            parent.setData(0, Qt.UserRole, team.id)
            self.tree.addTopLevelItem(parent)
            for person, ids in sorted(team.members.items(), key=lambda m: people[m[0]].casefold()):
                names = ", ".join(c.name for c in companies if c.id in ids) or "nenhuma"
                child = QTreeWidgetItem([people[person], names])
                child.setData(0, Qt.UserRole, team.id)
                child.setToolTip(1, names)
                parent.addChild(child)
            parent.setExpanded(True)
            if team.id == select:
                self.tree.setCurrentItem(parent)

    def _current_id(self) -> int | None:
        item = self.tree.currentItem()
        return item.data(0, Qt.UserRole) if item else None

    def _current(self) -> Team | None:
        return next((t for t in self.repo.teams() if t.id == self._current_id()), None)

    def _open(self, team: Team) -> None:
        if TeamDialog(self.repo, team, self).exec():
            self.refresh()

    def add(self) -> None:
        self._open(Team(None, ""))

    def edit(self) -> None:
        if team := self._current():
            self._open(team)

    def duplicate(self) -> None:
        if team := self._current():
            new_id = self.repo.duplicate_team(team.id)
            self.tree.clear()
            self.refresh(new_id)

    def delete(self) -> None:
        team = self._current()
        if team and confirm(self, "Excluir equipe", f"Excluir a configuração '{team.name}'?"):
            self.repo.delete_team(team.id)
            self.tree.clear()
            self.refresh()
