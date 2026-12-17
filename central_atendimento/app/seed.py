"""Equipes iniciais informadas pelo usuário. Depois de criadas, edite pela interface.
Nenhum link é preenchido: os endereços reais devem ser cadastrados em Empresas."""
import re

from .models import Attendant, Company, Team
from .repository import Repository

WEEKEND_ONLY = {"LUCKY"}

TEAMS = {
    "Equipe Eduardo + Alexandre + Sérgio": {
        "Eduardo": "ATIVE, GO FIBRA, G3, IDM, XINGU, GIGA-PE, PEDRO",
        "Alexandre": "BUZZ, ENET, MS, CABO, PRIVATE, LUCKY, BH",
        "Sérgio": "ULTRA, CIT, COAST, CLICK, HOUSE, G3LINK, SPEED",
    },
    "Equipe Sérgio + Alexandre": {
        "Sérgio": "ATIVE, G3, GIGA-PE, HOUSE, IDM, ULTRA, XINGU, COAST, MS, LUCKY, WEB SUL",
        "Alexandre": "BUZZ, CABO, ENET, PRIVATE, GO FIBRA, CIT, BH, G3LINK, PEDRO",
    },
    "Equipe Eduardo + Sérgio": {
        "Eduardo": "LUCKY, G3, G3LINK, BH, IDM, BUZIOS, GO FIBRA, PRIVATE, ENET, PEDRO",
        "Sérgio": "CABO, COAST, CIT, GIGA-PE, HOUSE, MS, ULTRA, ATIVE, XINGU, WEB SUL",
    },
}


def _key(name: str) -> str:
    """'G3 LINK' e 'G3LINK' são a mesma empresa."""
    return re.sub(r"[\s_-]", "", name).casefold()


def seed_initial_teams(repo: Repository) -> None:
    """Cria só o que falta; nunca altera o que já existe."""
    people = {a.name.casefold(): a.id for a in repo.attendants()}
    companies = {_key(c.name): c.id for c in repo.companies()}
    existing = {t.name.casefold() for t in repo.teams()}
    for team_name, members in TEAMS.items():
        if team_name.casefold() in existing:
            continue
        distribution = {}
        for person, names in members.items():
            if person.casefold() not in people:
                people[person.casefold()] = repo.save_attendant(Attendant(None, person))
            ids = set()
            for name in names.split(", "):
                if _key(name) not in companies:
                    companies[_key(name)] = repo.save_company(
                        Company(None, name, weekend_only=name in WEEKEND_ONLY))
                ids.add(companies[_key(name)])
            distribution[people[person.casefold()]] = ids
        repo.save_team(Team(None, team_name, distribution))
    repo.set_setting("seeded", "1")
