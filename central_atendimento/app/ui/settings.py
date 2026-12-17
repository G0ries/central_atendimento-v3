from datetime import datetime

from PySide6.QtWidgets import QCheckBox, QComboBox, QFileDialog, QFormLayout, QFrame, QLineEdit, QSpinBox

from ..backup import export_file, import_file
from ..browser import BROWSERS, find_executable
from ..paths import data_dir
from .theme import MODE_NAMES
from ..repository import Repository
from ..validators import ValidationError
from .widgets import Page, button, confirm, label, row, warn


class SettingsPage(Page):
    def __init__(self, repo: Repository, theme=None):
        super().__init__("Configurações", "As alterações são salvas automaticamente.")
        self.repo, self.theme = repo, theme
        card = QFrame()
        card.setObjectName("card")
        form = QFormLayout(card)
        form.setContentsMargins(20, 18, 20, 18)
        form.setVerticalSpacing(12)

        self.browser = QComboBox()
        for key, name in BROWSERS.items():
            self.browser.addItem(name, key)
        self.path = QLineEdit()
        self.browse = button("Procurar…", self._browse)
        self.status = label("", "muted")
        self.order = QComboBox()
        self.order.addItem("Manual (ordem da tela Empresas)", "manual")
        self.order.addItem("Alfabética", "alphabetical")
        self.delay = QSpinBox()
        self.delay.setRange(0, 10000)
        self.delay.setSingleStep(100)
        self.delay.setSuffix(" ms")
        self.warn_tabs = QSpinBox()
        self.warn_tabs.setRange(1, 500)
        self.warn_tabs.setSuffix(" abas")
        self.dedupe = QCheckBox("Não abrir o mesmo link duas vezes")

        self.theme_box = QComboBox()
        for key, name in MODE_NAMES.items():
            self.theme_box.addItem(name if key != "auto" else "Automático (segue o sistema)", key)
        self.operator = QComboBox()
        form.addRow("Tema", self.theme_box)
        form.addRow("Operador atual", self.operator)
        form.addRow("Navegador", self.browser)
        path_row = row(self.path, self.browse, stretch=False)
        form.addRow("Caminho (opção Outro)", path_row)
        form.addRow("", self.status)
        form.addRow("Ordem das empresas", self.order)
        form.addRow("Intervalo entre empresas", self.delay)
        form.addRow("Pedir confirmação acima de", self.warn_tabs)
        form.addRow("Duplicados", self.dedupe)
        self.body.addWidget(card)

        self.body.addLayout(row(button("Exportar cadastros…", self._export),
                                button("Importar cadastros…", self._import)))
        self.body.addWidget(label(f"Dados salvos em: {data_dir()}", "muted"))
        self.body.addStretch()

        self.loading = False
        for signal in (self.browser.currentIndexChanged, self.order.currentIndexChanged,
                       self.delay.valueChanged, self.warn_tabs.valueChanged,
                       self.dedupe.toggled, self.path.editingFinished, self.operator.currentIndexChanged):
            signal.connect(lambda *_: self._save())
        self.theme_box.currentIndexChanged.connect(lambda *_: self._set_theme())
        if theme:  # o tema também muda pelo botão do menu lateral
            theme.changed.connect(lambda _name: self._sync_theme())

    def refresh(self) -> None:
        self.loading = True
        self.theme_box.setCurrentIndex(max(0, self.theme_box.findData(self.theme.mode() if self.theme else "auto")))
        self.operator.clear()
        self.operator.addItem("Não definido", None)
        for person in self.repo.attendants():
            self.operator.addItem(person.name, person.id)
        saved = self.repo.setting("operator")
        self.operator.setCurrentIndex(max(0, self.operator.findData(int(saved)) if saved.isdigit() else 0))
        self.browser.setCurrentIndex(self.browser.findData(self.repo.setting("browser")))
        self.path.setText(self.repo.setting("browser_path"))
        self.order.setCurrentIndex(self.order.findData(self.repo.setting("order")))
        self.delay.setValue(int(self.repo.setting("delay_ms")))
        self.warn_tabs.setValue(int(self.repo.setting("warn_tabs")))
        self.dedupe.setChecked(self.repo.setting("dedupe") == "1")
        self.loading = False
        self._update_status()

    def _save(self) -> None:
        if self.loading:
            return
        for key, value in {
            "browser": self.browser.currentData(), "browser_path": self.path.text().strip(),
            "order": self.order.currentData(), "delay_ms": str(self.delay.value()),
            "warn_tabs": str(self.warn_tabs.value()), "dedupe": "1" if self.dedupe.isChecked() else "0",
            "operator": str(self.operator.currentData() or ""),
        }.items():
            self.repo.set_setting(key, value)
        self._update_status()

    def _sync_theme(self) -> None:
        self.loading = True
        self.theme_box.setCurrentIndex(max(0, self.theme_box.findData(self.theme.mode())))
        self.loading = False

    def _set_theme(self) -> None:
        if self.theme and not self.loading:
            self.theme.set_mode(self.theme_box.currentData())

    def _update_status(self) -> None:
        key = self.browser.currentData()
        self.path.setEnabled(key == "custom")
        self.browse.setEnabled(key == "custom")
        if key == "default":
            self.status.setText("Perfis do Chrome não se aplicam ao navegador padrão.")
        else:
            found = find_executable(key, self.path.text().strip())
            self.status.setText(f"Encontrado: {found}" if found else
                                "Não encontrado neste computador. Será usado o navegador padrão.")

    def _browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Executável do navegador")
        if path:
            self.path.setText(path)
            self._save()

    def _export(self) -> None:
        default = f"central-backup-{datetime.now():%Y-%m-%d}.json"
        path, _ = QFileDialog.getSaveFileName(self, "Exportar", default, "JSON (*.json)")
        if path:
            try:
                export_file(self.repo, path)
            except OSError as error:
                warn(self, f"Não foi possível salvar: {error}")

    def _import(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Importar", "", "JSON (*.json)")
        if not path or not confirm(self, "Importar", "Isso substitui atendentes e empresas atuais. "
                                   "Uma cópia de segurança será criada antes. Continuar?"):
            return
        try:
            export_file(self.repo, data_dir() / f"antes-da-importacao-{datetime.now():%Y%m%d-%H%M%S}.json")
            import_file(self.repo, path)
        except (ValidationError, OSError) as error:
            warn(self, str(error))
        self.refresh()
