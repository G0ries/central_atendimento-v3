import json
import sqlite3

import pytest

from app import browser
from app.backup import export_data, export_file, import_file
from app.database import MIGRATIONS, connect
from app.models import Attendant, Company, Link, Team
from app.planner import build_plan, default_checked, effective_distribution, scope_for, summarize
from app.repository import Repository
from app.seed import seed_initial_teams
from app.validators import ValidationError, clean_url, url_key


def company(name, urls, **extra):
    return Company(None, name, [Link("Atendimento", u) for u in urls], **extra)


def people(repo, *names):
    return [repo.save_attendant(Attendant(None, n)) for n in names]


def plan(repo, distribution, **kw):
    return build_plan(repo.companies(), distribution, **kw)


def test_distribution_depends_on_exact_team(repo):
    a, b, c = people(repo, "Eduardo", "Sérgio", "Alexandre")
    x = repo.save_company(company("X", ["https://x.example.com"]))
    y = repo.save_company(company("Y", ["https://y.example.com"]))
    repo.save_team(Team(None, "Dupla", {a: {x}, b: {y}}))
    repo.save_team(Team(None, "Trio", {a: {y}, b: set(), c: {x}}))
    assert [t.name for t in repo.teams_for({a, b})] == ["Dupla"]
    assert repo.teams_for({a, b, c})[0].members == {a: {y}, b: set(), c: {x}}
    assert repo.teams_for({a, c}) == [] and repo.teams_for({a}) == []


def test_four_members_shared_and_duplicates(repo):
    ids = people(repo, "A", "B", "C", "D")
    x = repo.save_company(company("X", ["https://x.example.com/"]))
    y = repo.save_company(company("Y", ["https://X.example.com:443"]))
    dist = {ids[0]: {x}, ids[1]: {x, y}, ids[2]: set(), ids[3]: set()}
    repo.save_team(Team(None, "Quatro", dist))
    result = plan(repo, repo.teams_for(set(ids))[0].members)
    assert (result.tab_count, result.shared, result.duplicates_removed) == (1, ["X"], 1)
    assert plan(repo, dist, dedupe=False).tab_count == 3


def test_same_url_in_different_profiles_is_kept(repo):
    ids = {repo.save_company(company(f"E{i}", ["https://erp.example.com"], chrome_profile=f"Profile {i}"))
           for i in (1, 2)}
    assert plan(repo, {1: ids}).tab_count == 2


def test_weekend_only_order_and_missing_links(repo):
    z = repo.save_company(company("Zeta", ["https://z.example.com"]))
    w = repo.save_company(company("Alfa", ["https://a.example.com"], weekend_only=True))
    v = repo.save_company(company("Vazia", []))
    dist = {1: {z, w, v}}
    assert plan(repo, dist, special_day=True).companies == ["Zeta", "Alfa", "Vazia"]
    weekday = plan(repo, dist, special_day=False)
    assert (weekday.not_today, weekday.without_links, weekday.tab_count) == (["Alfa"], ["Vazia"], 1)
    assert plan(repo, dist, order="alphabetical").companies == ["Alfa", "Vazia", "Zeta"]


def test_edit_duplicate_delete_and_cascades(repo):
    a, b = people(repo, "Eu", "Eduardo")
    x = repo.save_company(company("X", ["https://x.example.com"]))
    team = repo.save_team(Team(None, "Dupla", {a: {x}, b: set()}))
    copy = repo.duplicate_team(team)
    repo.duplicate_team(team)
    assert len(repo.teams_for({a, b})) == 3
    repo.save_team(Team(copy, "Só eu", {a: set()}))
    assert repo.teams_for({a})[0].name == "Só eu"
    with pytest.raises(ValidationError):
        repo.save_team(Team(copy, "dupla", {a: set()}))
    with pytest.raises(ValidationError):
        repo.save_team(Team(None, "Ninguém", {}))
    # editar a empresa não mexe nas equipes
    repo.save_company(Company(x, "X novo", [], weekend_only=True))
    assert repo.teams_for({a, b})[0].members[a] == {x}
    repo.delete_company(x)
    assert all(not ids for t in repo.teams() for ids in t.members.values())
    repo.delete_attendant(b)  # equipes com ele somem, em vez de encolher
    assert [t.name for t in repo.teams()] == ["Só eu"]


def test_initial_teams(repo):
    repo.save_company(company("G3 LINK", ["https://g3.example.com"]))
    seed_initial_teams(repo)
    seed_initial_teams(repo)  # repetir não duplica
    names = {a.name: a.id for a in repo.attendants()}
    e, al, s = names["Eduardo"], names["Alexandre"], names["Sérgio"]
    assert len(repo.teams()) == 3 and len(repo.companies()) == 23
    sizes = lambda ids: {p: len(c) for p, c in repo.teams_for(ids)[0].members.items()}
    assert sizes({e, al, s}) == {e: 7, al: 7, s: 7}
    assert sizes({s, al}) == {s: 11, al: 9}
    assert sizes({e, s}) == {e: 10, s: 10}
    assert [c.name for c in repo.companies() if c.weekend_only] == ["LUCKY"]


@pytest.mark.parametrize("bad", ["", "ftp://x.com", "javascript:alert(1)", "https://u:p@x.com",
                                 "https://x.com/?senha=1", "https://a b.com", "https://x.com:99999",
                                 "file:///etc/passwd", "--flag"])
def test_bad_urls(bad):
    if bad == "--flag":  # vira https://--flag, que nunca é lido como opção pelo navegador
        assert clean_url(bad).startswith("https://")
        return
    with pytest.raises(ValidationError):
        clean_url(bad)


def test_url_normalisation():
    assert clean_url(" painel.example.com ") == "https://painel.example.com"
    assert url_key("https://x.com/A") != url_key("https://x.com/a")


def test_validation_is_atomic_and_blocks_passwords(repo):
    people(repo, "Eu")
    repo.save_company(company("A", ["https://a.example.com"]))
    with pytest.raises(ValidationError):
        repo.save_attendant(Attendant(None, "eu"))
    with pytest.raises(ValidationError):
        repo.save_company(company("a", ["https://b.example.com"]))
    with pytest.raises(ValidationError):
        repo.save_company(company("B", ["https://b.example.com"], notes="senha: 123"))
    assert [c.links[0].url for c in repo.companies()] == ["https://a.example.com"]


def test_migration_from_v1_keeps_data(tmp_path):
    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.executescript(MIGRATIONS[0] + """
        INSERT INTO attendants VALUES (1,'Eu');
        INSERT INTO companies(id,name) VALUES (1,'X');
        INSERT INTO links(company_id,kind,url) VALUES (1,'Atendimento','https://x.example.com');
        INSERT INTO assignments VALUES (1,1);
        INSERT INTO history VALUES (1,'2026-12-14T08:00:00','["Eu"]','["X"]',1,1,'Concluído');
        PRAGMA user_version = 1;""")
    old.commit()
    old.close()
    repo = Repository(connect(path))
    assert repo.teams_for({1})[0].members == {1: {1}}
    assert repo.companies()[0].links[0].url == "https://x.example.com"
    assert repo.history()[0]["team"] == ""
    assert (tmp_path / "old.db.v1.bak").exists()


def test_export_import_v1_v2_and_broken_file(repo, tmp_path):
    seed_initial_teams(repo)
    backup = tmp_path / "b.json"
    export_file(repo, backup)
    other = Repository(connect(":memory:"))
    import_file(other, backup)
    assert export_data(other) == export_data(repo)
    broken = tmp_path / "bad.json"
    broken.write_text(backup.read_text(encoding="utf-8").replace('"LUCKY"', '"NAO EXISTE"', 1), encoding="utf-8")
    with pytest.raises(ValidationError):
        import_file(repo, broken)
    assert len(repo.teams()) == 3  # nada foi apagado
    old = tmp_path / "v1.json"
    old.write_text(json.dumps({"format": "central-atendimento", "version": 1, "attendants": ["Eu"],
                               "companies": [{"name": "X", "login_hint": "", "notes": "", "chrome_profile": "",
                                              "links": [], "attendants": ["Eu"]}]}))
    import_file(other, old)
    assert [t.name for t in other.teams()] == ["Distribuição anterior"]


def test_commands(monkeypatch):
    urls = ["https://a", "https://b"]
    assert browser.build_command("chrome", "c", urls, "Profile 1") == ["c", "--profile-directory=Profile 1", *urls]
    assert browser.build_command("firefox", "f", urls) == ["f", "--new-tab", urls[0], "--new-tab", urls[1]]
    calls = []
    monkeypatch.setattr(browser.webbrowser, "open_new_tab", lambda u: calls.append(u) or True)
    browser.Opener("default").open(urls)
    assert calls == urls
    monkeypatch.setattr(browser.webbrowser, "open_new_tab", lambda u: False)
    with pytest.raises(browser.BrowserError):
        browser.Opener("default").open(urls)


def test_modes_scope_and_summary(repo):
    a, b, c = people(repo, "Sérgio", "Eduardo", "Alexandre")
    ids = {n: repo.save_company(company(n, [f"https://{n}.example.com"])) for n in ("ATIVE", "G3", "PEDRO", "CABO")}
    members = {a: {ids["ATIVE"], ids["G3"]}, b: {ids["PEDRO"]}, c: {ids["CABO"]}}
    original = {k: set(v) for k, v in members.items()}
    companies = repo.companies()
    names = {a: "Sérgio", b: "Eduardo", c: "Alexandre"}

    scope = scope_for("team", members, None)
    assert plan(repo, effective_distribution(scope, default_checked("team", scope))).tab_count == 4

    scope = scope_for("mine", members, a)  # Pedro (do Eduardo) não entra
    checked = default_checked("mine", scope)
    mine = plan(repo, effective_distribution(scope, checked))
    assert mine.companies == ["ATIVE", "G3"]
    s = summarize("mine", names, companies, members, scope, checked, mine, a)
    assert (s.out_of_scope, s.operator, s.unselected) == (["PEDRO", "CABO"], "Sérgio", [])
    # sem operador, ou com operador fora da equipe, nada é oferecido
    assert scope_for("mine", members, None) == {} and scope_for("mine", members, 999) == {}

    scope = scope_for("custom", members, None)  # começa vazio e aceita qualquer atendente
    assert default_checked("custom", scope) == set()
    checked = {(b, ids["PEDRO"]), (a, ids["G3"])}
    custom = plan(repo, effective_distribution(scope, checked))
    assert custom.companies == ["G3", "PEDRO"]
    s = summarize("custom", names, companies, members, scope, checked, custom)
    assert (s.unselected, s.links, s.selected["Eduardo"]) == (["ATIVE", "CABO"], 2, ["PEDRO"])
    assert members == original  # marcar e desmarcar nunca altera a distribuição


def test_operator_is_cleared_when_deleted(repo):
    (a,) = people(repo, "Eu")
    repo.set_setting("operator", str(a))
    repo.delete_attendant(a)
    assert repo.setting("operator") == ""


def test_migration_v2_to_v3(tmp_path):
    path = tmp_path / "v2.db"
    old = sqlite3.connect(path)
    old.executescript(MIGRATIONS[0] + MIGRATIONS[1] + """
        INSERT INTO history(started_at,attendants,companies,planned,opened,status,team)
        VALUES ('2026-12-14T08:00:00','["Eu"]','["X"]',1,1,'Concluído','Equipe');
        PRAGMA user_version = 2;""")
    old.commit()
    old.close()
    repo = Repository(connect(path))
    assert repo.history()[0]["mode"] == "" and repo.history()[0]["team"] == "Equipe"
    repo.add_history(["Eu"], ["X"], 1, 1, "Concluído", "Equipe", "mine")
    assert repo.history()[0]["mode"] == "mine"
    assert (tmp_path / "v2.db.v2.bak").exists()
