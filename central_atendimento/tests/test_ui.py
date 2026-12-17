import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog

from app.models import Company, Link, Team
from app.seed import seed_initial_teams
from app.ui import dashboard
from app.ui.companies import CompanyDialog
from app.ui.main_window import MainWindow
from app.ui.teams import TeamDialog
from app.ui.theme import ThemeManager


@pytest.fixture(scope="module")
def qt():
    return QApplication.instance() or QApplication([])


class FakeOpener:
    calls = []
    warning = ""

    def __init__(self, *_):
        pass

    def open(self, urls, profile=""):
        self.calls.append(urls)


@pytest.fixture
def window(qt, repo, monkeypatch):
    monkeypatch.setattr(dashboard, "Opener", FakeOpener)
    monkeypatch.setattr(dashboard.ConfirmDialog, "exec", lambda self: QDialog.Accepted)
    FakeOpener.calls = []
    seed_initial_teams(repo)
    for c in repo.companies():
        c.links = [Link("Atendimento", f"https://example.com/{c.name.replace(' ', '-')}")]
        c.weekend_only = False
        repo.save_company(c)
    repo.set_setting("delay_ms", "0")
    return MainWindow(repo)


def ids_of(repo):
    return {a.name: a.id for a in repo.attendants()}


def company_id(repo, name):
    return next(c.id for c in repo.companies() if c.name == name)


def run(qt, page):
    page.start.click()
    for _ in range(2000):
        qt.processEvents()
        if not page.running:
            break
    return [url for urls in FakeOpener.calls for url in urls]


def pick(window, repo, *names):
    for name in names:
        window.dashboard.cards[ids_of(repo)[name]].click()


def test_team_of_the_day_and_start(qt, repo, window):
    page = window.dashboard
    pick(window, repo, "Sérgio")
    assert not page.start.isEnabled() and not page.board.cards  # nada é inventado
    assert not page.create_team.isHidden()
    pick(window, repo, "Alexandre")
    assert page.stat_tabs.value.text() == "20" and len(page.board.cards) == 2
    pick(window, repo, "Eduardo")
    assert page.stat_tabs.value.text() == "21" and len(page.board.cards) == 3
    assert len(run(qt, page)) == 21
    entry = repo.history()[0]
    assert entry["team"] == "Equipe Eduardo + Alexandre + Sérgio" and entry["mode"] == "team"
    for index in range(window.pages.count()):
        window.show_page(index)


def test_only_my_companies(qt, repo, window):
    page, ids = window.dashboard, ids_of(repo)
    pick(window, repo, "Sérgio", "Eduardo", "Alexandre")
    page.segments["mine"].click()
    # sem operador definido: nada abre (não se presume o primeiro selecionado)
    assert not page.start.isEnabled() and not page.board.cards
    assert "operador" in page.team_status.text().lower()
    page.operator_box.setCurrentIndex(page.operator_box.findData(ids["Eduardo"]))
    page.operator_box.activated.emit(page.operator_box.currentIndex())
    assert repo.setting("operator") == str(ids["Eduardo"]) and len(page.board.cards) == 1
    urls = run(qt, page)
    assert len(urls) == 7 and "https://example.com/PEDRO" in urls  # Pedro é do Eduardo nesta equipe
    assert "https://example.com/ULTRA" not in urls and "https://example.com/BUZZ" not in urls
    assert repo.history()[0]["mode"] == "mine" and repo.history()[0]["attendants"] == ["Eduardo"]
    # mesmo operador, outra equipe: usa a divisão daquela equipe (Pedro é do Alexandre)
    pick(window, repo, "Eduardo")
    page.operator_box.setCurrentIndex(page.operator_box.findData(ids["Alexandre"]))
    page.operator_box.activated.emit(page.operator_box.currentIndex())
    assert page.stat_companies.value.text() == "9/9"
    # o operador (Alexandre) não trabalha hoje: Eduardo e Sérgio
    pick(window, repo, "Eduardo", "Alexandre")
    assert "não está na equipe" in page.team_status.text() and not page.start.isEnabled()


def test_custom_selection_does_not_change_distribution(qt, repo, window):
    page, ids = window.dashboard, ids_of(repo)
    pick(window, repo, "Sérgio", "Eduardo", "Alexandre")
    before = [(t.name, t.members) for t in repo.teams()]
    page.board.boxes[(ids["Sérgio"], company_id(repo, "HOUSE"))].click()  # desmarca no modo equipe
    assert page.stat_tabs.value.text() == "20" and page.summary.unselected == ["HOUSE"]
    page.segments["custom"].click()  # herda as marcações atuais
    assert page.stat_tabs.value.text() == "20" and len(page.board.cards) == 3
    page.mark_none.click()
    assert page.stat_tabs.value.text() == "0" and not page.start.isEnabled()
    page.board.boxes[(ids["Alexandre"], company_id(repo, "CABO"))].click()
    page.board.boxes[(ids["Eduardo"], company_id(repo, "PEDRO"))].click()
    assert sorted(run(qt, page)) == ["https://example.com/CABO", "https://example.com/PEDRO"]
    page.segments["team"].click()  # voltar ao modo equipe restaura tudo marcado
    assert page.stat_tabs.value.text() == "21"
    assert [(t.name, t.members) for t in repo.teams()] == before


def test_theme_is_saved_and_applied(qt, repo, window):
    background = lambda: qt.palette().color(qt.palette().ColorRole.Window).name()
    window.theme.set_mode("dark")
    assert background() == "#10141d" and "#3478F6" in qt.styleSheet()
    assert ThemeManager(qt, repo).mode() == "dark"  # sobrevive a fechar e abrir
    window.theme_button.click()  # escuro -> claro
    assert repo.setting("theme") == "light" and background() == "#f3f5f9"
    assert window.pages.widget(5).theme_box.currentData() == "light"  # a tela de configurações acompanha
    window.theme_button.click()  # claro -> automático
    assert repo.setting("theme") == "auto"
    settings = window.pages.widget(5)
    settings.theme_box.setCurrentIndex(settings.theme_box.findData("dark"))
    assert repo.setting("theme") == "dark"
    window.show_page(0)
    window.theme.set_mode("light")


def test_operator_in_settings(qt, repo, window):
    settings = window.pages.widget(5)
    settings.refresh()
    sergio = ids_of(repo)["Sérgio"]
    settings.operator.setCurrentIndex(settings.operator.findData(sergio))
    assert repo.setting("operator") == str(sergio)
    window.show_page(0)
    assert window.dashboard.operator == sergio


def test_team_dialog_marks_cells(qt, repo):
    seed_initial_teams(repo)
    team = repo.teams()[0]
    dialog = TeamDialog(repo, Team(None, "Nova", {i: set() for i in team.members}))
    dialog.show()
    qt.processEvents()
    table = dialog.table
    rect = table.visualItemRect(table.item(0, 0))
    for _ in range(2):  # marca e desmarca
        QTest.mouseClick(table.viewport(), Qt.LeftButton, pos=rect.center())
    assert not any(dialog.data().members.values())
    QTest.mouseClick(table.viewport(), Qt.LeftButton, pos=rect.center())
    assert sum(map(len, dialog.data().members.values())) == 1
    dialog.accept()
    assert len(repo.teams()) == 4


def test_company_dialog_saves(qt, repo):
    dialog = CompanyDialog(repo, Company(None, ""))
    dialog.name.setText("Provedor X")
    dialog.table.cellWidget(0, 1).setText("x.example.com")
    dialog._add_link()
    dialog.table.cellWidget(1, 1).setText("fin.example.com")
    dialog.table.setCurrentCell(1, 2)
    dialog.table.cellWidget(1, 1).clearFocus()
    dialog._move(-1)
    dialog.weekend.setChecked(True)
    dialog.accept()
    saved = repo.companies()[0]
    assert [l.kind for l in saved.links] == ["Financeiro", "Atendimento"] and saved.weekend_only
