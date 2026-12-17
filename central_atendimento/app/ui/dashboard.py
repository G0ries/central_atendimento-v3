"""Tela inicial: equipe de hoje, modo de abertura e início do atendimento."""
import json
import logging
from datetime import date

from PySide6.QtCore import QPropertyAnimation, Qt, QTimer
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QDialog, QFrame, QGridLayout, QHBoxLayout,
                               QHeaderView, QProgressBar, QPushButton, QScrollArea, QTabWidget, QTextBrowser,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from ..browser import BrowserError, Opener
from ..models import Team
from ..planner import (MODES, SHORT_MODES, Plan, build_plan, default_checked, effective_distribution,
                       scope_for, summarize)
from ..repository import Repository
from ..seed import seed_initial_teams
from . import theme
from .icons import make_icon
from .summary import ConfirmDialog, summary_html
from .teams import TeamDialog
from .widgets import Page, StatCard, button, confirm, label, row, warn

COLUMNS = 5  # botões de atendente por fileira
CARD_WIDTH = 230  # largura mínima de cada card de distribuição


class TeamBoard(QScrollArea):
    """Um card por atendente, com uma caixa de seleção por empresa.
    O número de colunas acompanha a largura da janela."""

    def __init__(self, on_toggle):
        super().__init__()
        self.on_toggle = on_toggle
        self.setWidgetResizable(True)
        holder = QWidget()
        holder.setObjectName("page")
        self.grid = QGridLayout(holder)
        self.grid.setContentsMargins(0, 0, 4, 0)
        self.grid.setSpacing(10)
        self.grid.setAlignment(Qt.AlignTop)
        self.setWidget(holder)
        self.cards: list[QFrame] = []
        self.boxes: dict[tuple[int, int], QCheckBox] = {}
        self.counters: dict[int, tuple] = {}
        self.columns = 0

    def set_people(self, people: list[tuple[int, str, list[tuple[int, str, str]]]]) -> None:
        for card in self.cards:
            self.grid.removeWidget(card)
            card.hide()
            card.deleteLater()
        self.cards, self.boxes, self.counters = [], {}, {}
        for attendant, name, items in people:
            card = QFrame()
            card.setObjectName("card")
            layout = QVBoxLayout(card)
            layout.setContentsMargins(14, 12, 14, 12)
            layout.setSpacing(5)
            head = QHBoxLayout()
            title = label(name.upper(), "cardTitle")
            title.setTextFormat(Qt.PlainText)
            counter = label("", "muted")
            counter.setAlignment(Qt.AlignRight)
            head.addWidget(title, 1)
            head.addWidget(counter)
            layout.addLayout(head)
            for company, text, tip in items:
                box = QCheckBox(text.replace("&", "&&"))
                box.setToolTip(tip)
                box.setCursor(Qt.PointingHandCursor)
                box.toggled.connect(lambda state, a=attendant, c=company: self.on_toggle(a, c, state))
                self.boxes[(attendant, company)] = box
                layout.addWidget(box)
            if not items:
                layout.addWidget(label("Nenhuma empresa nesta equipe.", "muted"))
            layout.addStretch()
            self.counters[attendant] = (counter, len(items))
            self.cards.append(card)
        self.columns = 0
        self._arrange()

    def sync(self, checked: set[tuple[int, int]]) -> None:
        for key, box in self.boxes.items():
            box.blockSignals(True)
            box.setChecked(key in checked)
            box.blockSignals(False)
        self.update_counters(checked)

    def update_counters(self, checked: set[tuple[int, int]]) -> None:
        for attendant, (counter, total) in self.counters.items():
            done = sum(1 for key in self.boxes if key[0] == attendant and key in checked)
            counter.setText(f"{done}/{total}")

    def _arrange(self) -> None:
        if not self.cards:
            return
        columns = max(1, min(self.viewport().width() // CARD_WIDTH, max(len(self.cards), 2)))
        if columns == self.columns:
            return
        for column in range(self.grid.columnCount()):
            self.grid.setColumnStretch(column, 0)
        for index, card in enumerate(self.cards):
            self.grid.addWidget(card, index // columns, index % columns)
        for column in range(columns):
            self.grid.setColumnStretch(column, 1)
        self.columns = columns

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._arrange()


class DashboardPage(Page):
    def __init__(self, repo: Repository):
        super().__init__("Equipe de hoje", "Escolha quem trabalha hoje e como abrir os sistemas.")
        self.repo = repo
        self.cards = {}
        self.plan = Plan()
        self.team: Team | None = None
        self.scope: dict[int, set[int]] = {}
        self.checked: set[tuple[int, int]] = set()
        self.companies = []
        self.summary = None
        self.mode = "team"
        self.operator: int | None = None
        self._key = None
        self.queue = []
        self.batch_items = []
        self.running = False
        self.body.setSpacing(10)

        self.people_grid = QGridLayout()
        self.people_grid.setSpacing(8)
        self.body.addLayout(self.people_grid)

        # modo de abertura (botões segmentados) e operador
        self.segments = {}
        self.mode_group = QButtonGroup(self)
        modes = QHBoxLayout()
        modes.setSpacing(8)
        for key, text in MODES.items():
            segment = QPushButton(text)
            segment.setObjectName("segment")
            segment.setCheckable(True)
            segment.setCursor(Qt.PointingHandCursor)
            segment.clicked.connect(lambda _checked=False, k=key: self._set_mode(k))
            self.mode_group.addButton(segment)
            self.segments[key] = segment
            modes.addWidget(segment)
        modes.addSpacing(10)
        self.operator_label = label("Operador:", "muted")
        self.operator_label.setWordWrap(False)
        self.operator_box = QComboBox()
        self.operator_box.setMinimumWidth(170)
        self.operator_box.activated.connect(lambda _i: self._set_operator())
        modes.addWidget(self.operator_label)
        modes.addWidget(self.operator_box)
        modes.addStretch()
        self.body.addLayout(modes)

        self.stat_people = StatCard("atendentes")
        self.stat_companies = StatCard("empresas selecionadas")
        self.stat_tabs = StatCard("links (abas)")
        self.stat_mode = StatCard("modo de abertura", small=True)
        self.body.addLayout(row(self.stat_people, self.stat_companies, self.stat_tabs, self.stat_mode,
                                stretch=False))

        self.team_status = label("", "muted")
        self.team_choice = QComboBox()
        self.team_choice.setMinimumWidth(240)
        self.team_choice.activated.connect(lambda _index: self._choose_team())
        self.create_team = button("Cadastrar distribuição", self._create_team, "primary")
        self.seed = button("Carregar equipes iniciais", self._seed, "primary")
        self.holiday = QCheckBox("Hoje é feriado")
        self.holiday.clicked.connect(lambda _checked: self._toggle_holiday())
        status = row(self.team_choice, self.create_team, self.seed, stretch=False)
        status.insertWidget(0, self.team_status, 1)
        status.addWidget(self.holiday)
        self.body.addLayout(status)

        # abas: distribuição com caixas de seleção, ordem das abas e resumo
        self.dist_tab = QWidget()
        self.dist_tab.setObjectName("page")
        dist = QVBoxLayout(self.dist_tab)
        dist.setContentsMargins(0, 4, 0, 0)
        dist.setSpacing(8)
        self.mark_all = button("Marcar todas", lambda: self._set_all(True))
        self.mark_none = button("Desmarcar todas", lambda: self._set_all(False))
        hint = label("Marque o que quer abrir. Isso vale só para esta abertura e não altera a equipe.", "muted")
        hint.setWordWrap(False)
        dist.addLayout(row(self.mark_all, self.mark_none, hint))
        self.board = TeamBoard(self._toggled)
        dist.addWidget(self.board, 1)

        self.preview = QTreeWidget()
        self.preview.setHeaderLabels(["O que será aberto, na ordem", "Endereço"])
        self.preview.header().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.summary_view = QTextBrowser()
        self.tabs = QTabWidget()
        self.tabs.addTab(self.dist_tab, "Distribuição")
        self.tabs.addTab(self.preview, "Ordem das abas")
        self.tabs.addTab(self.summary_view, "Resumo")
        self.body.addWidget(self.tabs, 1)
        self.info = label("", "muted")
        self.body.addWidget(self.info)

        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress.hide()
        self.animation = QPropertyAnimation(self.progress, b"value", self)
        self.animation.setDuration(220)
        self.body.addWidget(self.progress)

        self.cancel = button("Cancelar", self._cancel)
        self.cancel.hide()
        self.start = button("INICIAR ATENDIMENTO", self.start_session, "start")
        self.start.setToolTip("Ctrl+Enter")
        footer = row(self.cancel, self.start, stretch=False)
        footer.insertStretch(0)
        self.body.addLayout(footer)
        self.restyle()

        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._open_next)

    def restyle(self) -> None:
        """Chamado quando o tema muda."""
        self.start.setIcon(make_icon("play", "#FFFFFF"))
        if self.summary is not None and not self.running:
            self.summary_view.setHtml(summary_html(self.summary))

    # ---------- seleção ----------
    def selected_ids(self) -> set[int]:
        return {i for i, card in self.cards.items() if card.isChecked()}

    def _operator(self) -> int | None:
        value = self.repo.setting("operator")
        known = {a.id for a in self.repo.attendants()}
        return int(value) if value.isdigit() and int(value) in known else None

    def _special_day(self) -> bool:
        return date.today().weekday() >= 5 or self.holiday.isChecked()

    def refresh(self) -> None:
        while self.people_grid.count():
            widget = self.people_grid.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        self.cards = {}
        saved = set(json.loads(self.repo.setting("selected")))
        attendants = self.repo.attendants()
        for index, person in enumerate(attendants):
            card = button(person.name.replace("&", "&&"), self._selection_changed, "person")
            card.setCheckable(True)
            card.setChecked(person.id in saved)
            self.people_grid.addWidget(card, index // COLUMNS, index % COLUMNS)
            self.cards[person.id] = card
        for column in range(COLUMNS):
            self.people_grid.setColumnStretch(column, 1)
        self.holiday.setChecked(self.repo.setting("holiday_date") == date.today().isoformat())
        self.operator_box.clear()
        self.operator_box.addItem("Escolher…", None)
        for person in attendants:
            self.operator_box.addItem(person.name, person.id)
        self._rebuild()

    def _selection_changed(self) -> None:
        self.repo.set_setting("selected", json.dumps(sorted(self.selected_ids())))
        self._rebuild()

    def _set_mode(self, mode: str) -> None:
        self.repo.set_setting("open_mode", mode)
        self._rebuild()

    def _set_operator(self) -> None:
        self.repo.set_setting("operator", str(self.operator_box.currentData() or ""))
        self._rebuild()

    def _seed(self) -> None:
        seed_initial_teams(self.repo)
        self.refresh()

    def _toggle_holiday(self) -> None:
        # vale só para a data de hoje
        self.repo.set_setting("holiday_date", date.today().isoformat() if self.holiday.isChecked() else "")
        self._rebuild()

    def _combo_key(self) -> str:
        return ",".join(map(str, sorted(self.selected_ids())))

    def _choose_team(self) -> None:
        choices = json.loads(self.repo.setting("team_choice"))
        choices[self._combo_key()] = self.team_choice.currentData()
        self.repo.set_setting("team_choice", json.dumps(choices))
        self._rebuild()

    def _create_team(self) -> None:
        names = [a.name for a in self.repo.attendants() if a.id in self.selected_ids()]
        draft = Team(None, ("Equipe " + " + ".join(names))[:80], {i: set() for i in self.selected_ids()})
        if TeamDialog(self.repo, draft, self).exec() == QDialog.Accepted:
            self.refresh()

    def _resolve_team(self) -> str:
        ids = self.selected_ids()
        matches = self.repo.teams_for(ids) if ids else []
        chosen = json.loads(self.repo.setting("team_choice")).get(self._combo_key())
        self.team = next((t for t in matches if t.id == chosen), matches[0] if matches else None)
        self.team_choice.clear()
        for team in matches:
            self.team_choice.addItem(team.name, team.id)
        if self.team:
            self.team_choice.setCurrentIndex(matches.index(self.team))
        self.team_choice.setVisible(len(matches) > 1)
        self.create_team.setVisible(bool(ids) and not matches)
        self.seed.setVisible(not self.repo.teams() and not self.repo.attendants())
        if not ids:
            return "Nenhum atendente selecionado."
        if not matches:
            return "Não há distribuição salva para esta combinação de atendentes."
        if len(matches) > 1:
            return "Há mais de uma configuração para esta equipe:"
        return f"Configuração: {self.team.name}"

    # ---------- reconstrução (equipe, modo ou operador mudaram) ----------
    def _rebuild(self) -> None:
        text = self._resolve_team()
        members = self.team.members if self.team else {}
        mode = self.repo.setting("open_mode")
        self.mode = mode if mode in MODES else "team"
        self.operator = self._operator()
        names = {a.id: a.name for a in self.repo.attendants()}

        self.segments[self.mode].setChecked(True)
        in_mine = self.mode == "mine"
        self.operator_label.setVisible(in_mine)
        self.operator_box.setVisible(in_mine)
        self.operator_box.setCurrentIndex(max(0, self.operator_box.findData(self.operator)))
        if self.team and in_mine:
            if self.operator is None:
                text = "Escolha quem é o operador para usar este modo."
            elif self.operator not in members:
                text = f"{names[self.operator]} não está na equipe de hoje."
            else:
                text += f" · Operador: {names[self.operator]}"
        self.team_status.setText(text)

        self.scope = scope_for(self.mode, members, self.operator)
        signature = tuple(sorted((a, tuple(sorted(c))) for a, c in self.scope.items()))
        key = (self.team.id if self.team else None, self.mode, signature)
        if key != self._key:
            pairs = {(a, c) for a, ids in self.scope.items() for c in ids}
            # trocar para Personalizado mantém o que já estava marcado
            carry = (self.mode == "custom" and self._key and self.team and self._key[0] == key[0]
                     and self._key[1] != "custom")
            self.checked = (self.checked & pairs) if carry else default_checked(self.mode, self.scope)
            self._key = key

        self.companies = self.repo.companies()
        ordered = self._ordered()
        special = self._special_day()
        people = []
        for attendant in sorted(self.scope, key=lambda a: names[a].casefold()):
            items = []
            for company in ordered:
                if company.id not in self.scope[attendant]:
                    continue
                note, tip = "", ""
                if company.weekend_only and not special:
                    note, tip = "  (hoje não abre)", "Só abre em fins de semana e feriados."
                elif not any(link.auto_open for link in company.links):
                    note, tip = "  (sem link)", "Cadastre um link em Empresas."
                items.append((company.id, company.name + note, tip))
            people.append((attendant, names[attendant], items))
        self.board.set_people(people)
        self.board.sync(self.checked)
        self._recalc()

    def _ordered(self):
        if self.repo.setting("order") == "alphabetical":
            return sorted(self.companies, key=lambda c: c.name.casefold())
        return self.companies

    def _toggled(self, attendant: int, company: int, state: bool) -> None:
        (self.checked.add if state else self.checked.discard)((attendant, company))
        self.board.update_counters(self.checked)
        self._recalc()

    def _set_all(self, value: bool) -> None:
        self.checked = ({(a, c) for a, ids in self.scope.items() for c in ids} if value else set())
        self.board.sync(self.checked)
        self._recalc()

    # ---------- cálculo (as caixas mudaram) ----------
    def _recalc(self) -> None:
        distribution = effective_distribution(self.scope, self.checked)
        self.plan = build_plan(self.companies, distribution, self.repo.setting("dedupe") == "1",
                               self.repo.setting("order"), self._special_day())
        names = {a.id: a.name for a in self.repo.attendants()}
        members = self.team.members if self.team else {}
        self.summary = summarize(self.mode, names, self._ordered(), members, self.scope, self.checked,
                                 self.plan, self.operator)
        offered = len(set().union(*self.scope.values())) if self.scope else 0
        self.stat_people.value.setText(str(len(self.selected_ids())))
        self.stat_companies.value.setText(f"{len(self.plan.companies)}/{offered}")
        self.stat_tabs.value.setText(str(self.plan.tab_count))
        self.stat_mode.value.setText(SHORT_MODES[self.mode])
        self.mark_all.setEnabled(bool(self.scope))
        self.mark_none.setEnabled(bool(self.scope))

        self.preview.clear()
        self.batch_items = []
        for batch in self.plan.batches:
            title = batch.company + (f"  (perfil: {batch.profile})" if batch.profile else "")
            parent = QTreeWidgetItem([title])
            parent.setData(0, Qt.UserRole, title)
            for kind, url in batch.links:
                parent.addChild(QTreeWidgetItem([kind, url]))
            self.preview.addTopLevelItem(parent)
            parent.setExpanded(True)
            self.batch_items.append(parent)
        self.summary_view.setHtml(summary_html(self.summary))

        notes = []
        if self.summary.unselected:
            notes.append(f"{len(self.summary.unselected)} empresa(s) não selecionada(s)")
        if self.plan.not_today:
            notes.append("Só fim de semana/feriado: " + ", ".join(self.plan.not_today))
        if self.plan.without_links:
            notes.append(f"{len(self.plan.without_links)} empresa(s) sem link: cadastre em Empresas")
        self.info.setText(" · ".join(notes))
        self.start.setEnabled(bool(self.plan.batches) and not self.running)

    # ---------- abertura ----------
    def start_session(self) -> None:
        if self.running:
            return
        self._recalc()
        if not self.plan.batches:
            return
        over = self.plan.tab_count > int(self.repo.setting("warn_tabs"))
        if ConfirmDialog(summary_html(self.summary), self.plan.tab_count, over, self).exec() != QDialog.Accepted:
            return
        opener = Opener(self.repo.setting("browser"), self.repo.setting("browser_path"))
        if opener.warning and not confirm(self, "Navegador não encontrado", opener.warning + "\n\nContinuar?"):
            return
        self.opener = opener
        names = {a.id: a.name for a in self.repo.attendants()}
        distribution = effective_distribution(self.scope, self.checked)
        self.names = [names[a] for a in sorted(distribution, key=lambda x: names[x].casefold()) if distribution[a]]
        self.queue = list(self.plan.batches)
        self.active = self.plan
        self.team_name = self.team.name
        self.run_mode = self.mode
        self.opened, self.errors = 0, []
        self._set_running(True)
        self.tabs.setCurrentWidget(self.preview)
        self.progress.setMaximum(len(self.queue))
        self.progress.setValue(0)
        self._open_next()

    def _open_next(self) -> None:
        batch = self.queue.pop(0)
        index = len(self.active.batches) - len(self.queue) - 1
        item = self.batch_items[index]
        title = item.data(0, Qt.UserRole)
        item.setText(0, "▶  " + title)
        self.preview.scrollToItem(item)
        try:
            self.opener.open(batch.urls, batch.profile)
            self.opened += len(batch.urls)
            item.setText(0, "✓  " + title)
        except BrowserError as error:
            logging.error("Falha ao abrir %s: %s", batch.company, error)
            self.errors.append(f"{batch.company}: {error}")
            item.setText(0, "✗  " + title)
        done = index + 1
        self.animation.stop()
        self.animation.setStartValue(self.progress.value())
        self.animation.setEndValue(done)
        self.animation.start()
        self.info.setText(f"Abrindo… {batch.company} ({done} de {len(self.active.batches)})")
        if self.queue:
            self.timer.start(int(self.repo.setting("delay_ms")))
        else:
            self._finish("Concluído" if not self.errors else "Com falhas")

    def _cancel(self) -> None:
        self.timer.stop()
        self.queue = []
        self._finish("Cancelado")

    def _finish(self, status: str) -> None:
        self.animation.stop()
        self.repo.add_history(self.names, self.active.companies, self.active.tab_count, self.opened, status,
                              self.team_name, self.run_mode)
        self._set_running(False)
        self.start.setEnabled(bool(self.plan.batches))
        self.info.setText(f"{status}: {self.opened} de {self.active.tab_count} abas enviadas ao navegador.")
        if self.errors:
            warn(self, "Algumas empresas não abriram:\n\n" + "\n".join(self.errors))

    def _set_running(self, running: bool) -> None:
        self.running = running
        self.progress.setVisible(running)
        self.cancel.setVisible(running)
        self.start.setEnabled(not running)
        for widget in (*self.cards.values(), *self.segments.values(), self.team_choice, self.create_team,
                       self.holiday, self.operator_box, self.dist_tab):
            widget.setEnabled(not running)
