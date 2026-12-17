"""Exportação e importação dos cadastros em JSON (não há senhas no banco)."""
import json
from pathlib import Path

from .database import connect
from .models import Attendant, Company, Link, Team
from .repository import Repository
from .validators import ValidationError

FORMAT = "central-atendimento"
# browser_path fica de fora: é específico de cada computador e executa um programa.
PORTABLE = ("delay_ms", "dedupe", "order", "warn_tabs")


def export_data(repo: Repository) -> dict:
    people = {a.id: a.name for a in repo.attendants()}
    companies = repo.companies()
    names = {c.id: c.name for c in companies}
    return {
        "format": FORMAT,
        "version": 2,
        "attendants": list(people.values()),
        "companies": [{
            "name": c.name,
            "login_hint": c.login_hint,
            "notes": c.notes,
            "chrome_profile": c.chrome_profile,
            "weekend_only": c.weekend_only,
            "links": [{"kind": l.kind, "url": l.url, "auto_open": l.auto_open} for l in c.links],
        } for c in companies],
        "teams": [{
            "name": t.name,
            "members": {people[a]: sorted(names[c] for c in ids) for a, ids in t.members.items()},
        } for t in repo.teams()],
        "settings": {k: repo.setting(k) for k in PORTABLE},
    }


def export_file(repo: Repository, path: Path | str) -> None:
    Path(path).write_text(json.dumps(export_data(repo), ensure_ascii=False, indent=2), encoding="utf-8")


def _load(target: Repository, data: dict) -> None:
    people = {n.casefold(): target.save_attendant(Attendant(None, n)) for n in data["attendants"]}
    companies, previous = {}, {}
    for c in data["companies"]:
        company_id = target.save_company(Company(
            None, c["name"],
            links=[Link(l["kind"], l["url"], bool(l["auto_open"])) for l in c["links"]],
            login_hint=c["login_hint"], notes=c["notes"], chrome_profile=c["chrome_profile"],
            weekend_only=bool(c.get("weekend_only", False)),
        ))
        companies[c["name"].casefold()] = company_id
        if data["version"] == 1:  # backup antigo: distribuição fixa por atendente
            for person in c["attendants"]:
                previous.setdefault(people[person.casefold()], set()).add(company_id)
    if previous:
        target.save_team(Team(None, "Distribuição anterior", previous))
    for t in data.get("teams", []):
        target.save_team(Team(None, t["name"], {
            people[person.casefold()]: {companies[n.casefold()] for n in names}
            for person, names in t["members"].items()}))
    for key, value in data.get("settings", {}).items():
        if key in PORTABLE:
            if key in ("delay_ms", "warn_tabs"):
                int(value)
            target.set_setting(key, str(value))


def import_file(repo: Repository, path: Path | str) -> None:
    """Substitui os cadastros. O arquivo é validado num banco temporário antes."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if data.get("format") != FORMAT or data.get("version") not in (1, 2):
            raise ValidationError("Este arquivo não é um backup da Central de Atendimento.")
        _load(Repository(connect(":memory:")), data)
    except ValidationError:
        raise
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise ValidationError(f"Arquivo inválido ou corrompido ({error}).") from error
    with repo.conn:
        for table in ("teams", "links", "companies", "attendants"):
            repo.conn.execute(f"DELETE FROM {table}")
    _load(repo, data)
    repo.set_setting("selected", "[]")
    repo.set_setting("team_choice", "{}")
    repo.set_setting("seeded", "1")
    repo.set_setting("operator", "")  # o operador é um id local; os ids mudam na importação
