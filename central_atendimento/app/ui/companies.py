"""Cadastro de empresas e seus links."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHeaderView, QLineEdit,
                               QListWidget, QListWidgetItem, QPlainTextEdit, QTableWidget, QTableWidgetItem,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout)

from ..models import LINK_KINDS, Company, Link
from ..repository import Repository
from ..validators import ValidationError
from .widgets import Page, button, confirm, label, row, warn


class CompanyDialog(QDialog):
    def __init__(self, repo: Repository, company: Company, parent=None):
        super().__init__(parent)
        self.repo, self.company = repo, company
        self.setWindowTitle("Editar empresa" if company.id else "Nova empresa")
        self.resize(720, 640)
        layout = QVBoxLayout(self)

        form = QFormLayout()
        self.name = QLineEdit(company.name)
        self.login = QLineEdit(company.login_hint)
        self.login.setPlaceholderText("Usuário ou identificação (nunca a senha)")
        self.profile = QLineEdit(company.chrome_profile)
        self.profile.setPlaceholderText("Opcional. Ex.: Profile 1 (veja chrome://version)")
        self.notes = QPlainTextEdit(company.notes)
        self.notes.setMaximumHeight(70)
        self.notes.setTabChangesFocus(True)
        form.addRow("Nome", self.name)
        form.addRow("Login", self.login)
        form.addRow("Perfil do Chrome", self.profile)
        form.addRow("Observações", self.notes)
        self.weekend = QCheckBox("Abrir somente em fins de semana e feriados")
        self.weekend.setChecked(company.weekend_only)
        form.addRow("", self.weekend)
        layout.addLayout(form)

        layout.addWidget(label("Links (abrem na ordem abaixo; desmarque os que não devem abrir sozinhos)", "muted"))
        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Tipo", "Endereço", "Abrir"])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        self.table.setColumnWidth(0, 160)
        self.table.setColumnWidth(2, 60)
        self.table.verticalHeader().setDefaultSectionSize(44)
        self.table.verticalHeader().hide()
        layout.addWidget(self.table, 1)
        layout.addLayout(row(button("Adicionar link", self._add_link), button("Remover", self._remove_link),
                             button("Subir", lambda: self._move(-1)), button("Descer", lambda: self._move(1))))
        for link in company.links or [Link(LINK_KINDS[0], "")]:
            self._insert(link)

        layout.addWidget(label("Quem atende esta empresa é definido em Gerenciar equipes.", "muted"))

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.button(QDialogButtonBox.Save).setText("Salvar")
        buttons.button(QDialogButtonBox.Save).setObjectName("primary")
        buttons.button(QDialogButtonBox.Cancel).setText("Cancelar")
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _insert(self, link: Link, index: int | None = None) -> None:
        index = self.table.rowCount() if index is None else index
        self.table.insertRow(index)
        kind = QComboBox()
        kind.addItems(LINK_KINDS)
        if link.kind not in LINK_KINDS:
            kind.addItem(link.kind)
        kind.setCurrentText(link.kind)
        url = QLineEdit(link.url)
        url.setPlaceholderText("https://…")
        self.table.setCellWidget(index, 0, kind)
        self.table.setCellWidget(index, 1, url)
        check = QTableWidgetItem()
        check.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable)
        check.setCheckState(Qt.Checked if link.auto_open else Qt.Unchecked)
        self.table.setItem(index, 2, check)

    def _read(self, index: int) -> Link:
        return Link(self.table.cellWidget(index, 0).currentText(), self.table.cellWidget(index, 1).text(),
                    self.table.item(index, 2).checkState() == Qt.Checked)

    def _current_row(self) -> int:
        focused = self.focusWidget()
        for index in range(self.table.rowCount()):
            if focused in (self.table.cellWidget(index, 0), self.table.cellWidget(index, 1)):
                return index
        return self.table.currentRow()

    def _add_link(self) -> None:
        self._insert(Link(LINK_KINDS[min(self.table.rowCount(), 3)], ""))
        self.table.cellWidget(self.table.rowCount() - 1, 1).setFocus()

    def _remove_link(self) -> None:
        index = self._current_row()
        self.table.removeRow(index if index >= 0 else self.table.rowCount() - 1)

    def _move(self, step: int) -> None:
        index = self._current_row()
        target = index + step
        if index < 0 or not 0 <= target < self.table.rowCount():
            return
        link = self._read(index)
        self.table.removeRow(index)
        self._insert(link, target)
        self.table.setCurrentCell(target, 2)

    def data(self) -> Company:
        links = [self._read(i) for i in range(self.table.rowCount())]
        return Company(self.company.id, self.name.text(), [l for l in links if l.url.strip()],
                       self.login.text(), self.notes.toPlainText(), self.profile.text(),
                       self.weekend.isChecked())

    def accept(self) -> None:
        try:
            self.repo.save_company(self.data())
        except ValidationError as error:
            warn(self, str(error))  # o diálogo continua aberto com os dados
            return
        super().accept()


class CompaniesPage(Page):
    def __init__(self, repo: Repository):
        super().__init__("Empresas", "A ordem desta lista é a ordem de abertura das abas (modo manual).")
        self.repo = repo
        self.search = QLineEdit()
        self.search.setPlaceholderText("Buscar empresa…")
        self.search.textChanged.connect(lambda _text: self.refresh())
        self.body.addWidget(self.search)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Empresa", "Links", "Quando abre", "Observações"])
        self.tree.setRootIsDecorated(False)
        for column, width in enumerate((200, 230, 190)):
            self.tree.setColumnWidth(column, width)
        self.tree.itemDoubleClicked.connect(lambda *_: self.edit())
        self.body.addWidget(self.tree, 1)
        self.body.addLayout(row(
            button("Nova empresa", self.add, "primary"), button("Editar", self.edit),
            button("Subir", lambda: self.move(-1)), button("Descer", lambda: self.move(1)),
            button("Excluir", self.delete, "danger")))

    def _current(self) -> Company | None:
        item = self.tree.currentItem()
        if not item:
            return None
        return next((c for c in self.repo.companies() if c.id == item.data(0, Qt.UserRole)), None)

    def refresh(self) -> None:
        current = self.tree.currentItem()
        selected = current.data(0, Qt.UserRole) if current else None
        self.tree.clear()
        query = self.search.text().casefold().strip()
        for company in self.repo.companies():
            if query not in company.name.casefold():
                continue
            links = ", ".join(l.kind for l in company.links) or "⚠ sem link"
            when = "Fim de semana/feriado" if company.weekend_only else "Todos os dias"
            item = QTreeWidgetItem([company.name, links, when,
                                    company.notes.replace("\n", " ")])
            item.setData(0, Qt.UserRole, company.id)
            self.tree.addTopLevelItem(item)
            if company.id == selected:
                self.tree.setCurrentItem(item)

    def _open_dialog(self, company: Company) -> None:
        if CompanyDialog(self.repo, company, self).exec():
            self.refresh()

    def add(self) -> None:
        self._open_dialog(Company(None, ""))

    def edit(self) -> None:
        if company := self._current():
            self._open_dialog(company)

    def move(self, step: int) -> None:
        if company := self._current():
            self.repo.move_company(company.id, step)
            self.refresh()

    def delete(self) -> None:
        company = self._current()
        if company and confirm(self, "Excluir empresa", f"Excluir {company.name} e seus links? Ela sairá de todas as equipes."):
            self.repo.delete_company(company.id)
            self.refresh()
