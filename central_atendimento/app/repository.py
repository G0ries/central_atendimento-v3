"""Todo o acesso ao banco passa por aqui."""
import json
import sqlite3
from datetime import datetime

from .models import Attendant, Company, Link, Team
from .validators import ValidationError, clean_name, clean_profile, clean_text, clean_url

DEFAULT_SETTINGS = {
    "browser": "chrome",
    "browser_path": "",
    "delay_ms": "400",
    "dedupe": "1",
    "order": "manual",
    "warn_tabs": "60",
    "selected": "[]",
    "team_choice": "{}",
    "holiday_date": "",
    "seeded": "0",
    "theme": "auto",
    "operator": "",
    "open_mode": "team",
}


class Repository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    # ---------- atendentes ----------
    def attendants(self) -> list[Attendant]:
        rows = self.conn.execute("SELECT id, name FROM attendants ORDER BY name COLLATE NOCASE")
        return [Attendant(r["id"], r["name"]) for r in rows]

    def save_attendant(self, attendant: Attendant) -> int:
        name = clean_name(attendant.name, "nome do atendente")
        try:
            with self.conn:
                if attendant.id is None:
                    return self.conn.execute("INSERT INTO attendants(name) VALUES (?)", (name,)).lastrowid
                self.conn.execute("UPDATE attendants SET name=? WHERE id=?", (name, attendant.id))
                return attendant.id
        except sqlite3.IntegrityError:
            raise ValidationError(f"Já existe um atendente chamado '{name}'.") from None

    def delete_attendant(self, attendant_id: int) -> None:
        """Equipes com essa pessoa são excluídas: sem ela, a divisão deixa de valer."""
        if self.setting("operator") == str(attendant_id):
            self.set_setting("operator", "")
        with self.conn:
            self.conn.execute(
                "DELETE FROM teams WHERE id IN (SELECT team_id FROM team_members WHERE attendant_id=?)",
                (attendant_id,))
            self.conn.execute("DELETE FROM attendants WHERE id=?", (attendant_id,))

    # ---------- equipes ----------
    def teams(self) -> list[Team]:
        result = {r["id"]: Team(r["id"], r["name"])
                  for r in self.conn.execute("SELECT * FROM teams ORDER BY name COLLATE NOCASE")}
        for r in self.conn.execute("SELECT * FROM team_members"):
            result[r["team_id"]].members[r["attendant_id"]] = set()
        for r in self.conn.execute("SELECT * FROM team_assignments"):
            result[r["team_id"]].members[r["attendant_id"]].add(r["company_id"])
        return list(result.values())

    def teams_for(self, attendant_ids: set[int]) -> list[Team]:
        """Somente composições idênticas à seleção."""
        return [t for t in self.teams() if set(t.members) == set(attendant_ids)]

    def save_team(self, team: Team) -> int:
        name = clean_name(team.name, "nome da equipe")
        if not team.members:
            raise ValidationError("Escolha pelo menos um atendente para a equipe.")
        try:
            with self.conn:
                if team.id is None:
                    team_id = self.conn.execute("INSERT INTO teams(name) VALUES (?)", (name,)).lastrowid
                else:
                    team_id = team.id
                    self.conn.execute("UPDATE teams SET name=? WHERE id=?", (name, team_id))
                    self.conn.execute("DELETE FROM team_members WHERE team_id=?", (team_id,))
                self.conn.executemany("INSERT INTO team_members VALUES (?,?)",
                                      [(team_id, a) for a in team.members])
                self.conn.executemany("INSERT INTO team_assignments VALUES (?,?,?)",
                                      [(team_id, a, c) for a, ids in team.members.items() for c in ids])
            return team_id
        except sqlite3.IntegrityError as error:
            if "teams.name" in str(error):
                raise ValidationError(f"Já existe uma equipe chamada '{name}'.") from None
            raise

    def delete_team(self, team_id: int) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM teams WHERE id=?", (team_id,))

    def duplicate_team(self, team_id: int) -> int:
        source = next(t for t in self.teams() if t.id == team_id)
        names = {t.name.casefold() for t in self.teams()}
        number, name = 1, f"{source.name[:68]} (cópia)"
        while name.casefold() in names:
            number += 1
            name = f"{source.name[:66]} (cópia {number})"
        return self.save_team(Team(None, name, source.members))

    # ---------- empresas ----------
    def companies(self) -> list[Company]:
        result = {}
        for r in self.conn.execute("SELECT * FROM companies ORDER BY position, id"):
            result[r["id"]] = Company(
                r["id"], r["name"], login_hint=r["login_hint"], notes=r["notes"],
                chrome_profile=r["chrome_profile"], weekend_only=bool(r["weekend_only"]),
            )
        for r in self.conn.execute("SELECT * FROM links ORDER BY position, id"):
            result[r["company_id"]].links.append(Link(r["kind"], r["url"], bool(r["auto_open"])))
        return list(result.values())

    def save_company(self, company: Company) -> int:
        name = clean_name(company.name, "nome da empresa")
        login = clean_text(company.login_hint, "Login / identificação")
        notes = clean_text(company.notes, "Observações")
        profile = clean_profile(company.chrome_profile)
        links = [Link(l.kind, clean_url(l.url), l.auto_open) for l in company.links]
        try:
            with self.conn:  # tudo ou nada
                if company.id is None:
                    company_id = self.conn.execute(
                        "INSERT INTO companies(name, login_hint, notes, chrome_profile, weekend_only, position) "
                        "VALUES (?,?,?,?,?,(SELECT COALESCE(MAX(position),0)+1 FROM companies))",
                        (name, login, notes, profile, company.weekend_only),
                    ).lastrowid
                else:
                    company_id = company.id
                    self.conn.execute(
                        "UPDATE companies SET name=?, login_hint=?, notes=?, chrome_profile=?, weekend_only=? "
                        "WHERE id=?",
                        (name, login, notes, profile, company.weekend_only, company_id),
                    )
                self.conn.execute("DELETE FROM links WHERE company_id=?", (company_id,))
                self.conn.executemany(
                    "INSERT INTO links(company_id, kind, url, auto_open, position) VALUES (?,?,?,?,?)",
                    [(company_id, l.kind, l.url, l.auto_open, i) for i, l in enumerate(links)],
                )
            return company_id
        except sqlite3.IntegrityError as error:
            if "companies.name" in str(error):
                raise ValidationError(f"Já existe uma empresa chamada '{name}'.") from None
            raise

    def delete_company(self, company_id: int) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM companies WHERE id=?", (company_id,))

    def move_company(self, company_id: int, step: int) -> None:
        ids = [c.id for c in self.companies()]
        i = ids.index(company_id)
        j = i + step
        if 0 <= j < len(ids):
            ids[i], ids[j] = ids[j], ids[i]
            with self.conn:
                self.conn.executemany(
                    "UPDATE companies SET position=? WHERE id=?", [(p, c) for p, c in enumerate(ids, 1)]
                )

    # ---------- configurações ----------
    def setting(self, key: str) -> str:
        row = self.conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row["value"] if row else DEFAULT_SETTINGS[key]

    def set_setting(self, key: str, value: str) -> None:
        with self.conn:
            self.conn.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (key, value))

    # ---------- histórico ----------
    def add_history(self, attendants: list[str], companies: list[str],
                    planned: int, opened: int, status: str, team: str = "", mode: str = "") -> None:
        with self.conn:
            self.conn.execute(
                "INSERT INTO history(started_at, attendants, companies, planned, opened, status, team, mode) "
                "VALUES (?,?,?,?,?,?,?,?)",
                (datetime.now().isoformat(timespec="seconds"), json.dumps(attendants, ensure_ascii=False),
                 json.dumps(companies, ensure_ascii=False), planned, opened, status, team, mode),
            )

    def history(self, limit: int = 100) -> list[dict]:
        rows = self.conn.execute("SELECT * FROM history ORDER BY id DESC LIMIT ?", (limit,))
        return [{**dict(r), "attendants": json.loads(r["attendants"]),
                 "companies": json.loads(r["companies"])} for r in rows]

    def clear_history(self) -> None:
        with self.conn:
            self.conn.execute("DELETE FROM history")
