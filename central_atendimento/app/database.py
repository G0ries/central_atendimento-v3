"""Conexão e versionamento do esquema SQLite."""
import sqlite3
from pathlib import Path

# Para evoluir o banco (escalas, turnos...), acrescente um novo item a MIGRATIONS.
MIGRATIONS = [
    """
    CREATE TABLE attendants (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL UNIQUE COLLATE NOCASE
    );
    CREATE TABLE companies (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL UNIQUE COLLATE NOCASE,
        login_hint TEXT NOT NULL DEFAULT '',
        notes TEXT NOT NULL DEFAULT '',
        chrome_profile TEXT NOT NULL DEFAULT '',
        position INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE links (
        id INTEGER PRIMARY KEY,
        company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
        kind TEXT NOT NULL,
        url TEXT NOT NULL,
        auto_open INTEGER NOT NULL DEFAULT 1,
        position INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE assignments (
        attendant_id INTEGER NOT NULL REFERENCES attendants(id) ON DELETE CASCADE,
        company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
        PRIMARY KEY (attendant_id, company_id)
    );
    CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    CREATE TABLE history (
        id INTEGER PRIMARY KEY,
        started_at TEXT NOT NULL,
        attendants TEXT NOT NULL,
        companies TEXT NOT NULL,
        planned INTEGER NOT NULL,
        opened INTEGER NOT NULL,
        status TEXT NOT NULL
    );
    """,
    # 2: a distribuição passa a depender da equipe.
    """
    CREATE TABLE teams (
        id INTEGER PRIMARY KEY,
        name TEXT NOT NULL UNIQUE COLLATE NOCASE
    );
    CREATE TABLE team_members (
        team_id INTEGER NOT NULL REFERENCES teams(id) ON DELETE CASCADE,
        attendant_id INTEGER NOT NULL REFERENCES attendants(id) ON DELETE CASCADE,
        PRIMARY KEY (team_id, attendant_id)
    );
    CREATE TABLE team_assignments (
        team_id INTEGER NOT NULL,
        attendant_id INTEGER NOT NULL,
        company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE CASCADE,
        PRIMARY KEY (team_id, attendant_id, company_id),
        FOREIGN KEY (team_id, attendant_id)
            REFERENCES team_members(team_id, attendant_id) ON DELETE CASCADE
    );
    INSERT INTO teams(id, name)
        SELECT 1, 'Distribuição anterior' WHERE EXISTS (SELECT 1 FROM assignments);
    INSERT INTO team_members SELECT DISTINCT 1, attendant_id FROM assignments;
    INSERT INTO team_assignments SELECT 1, attendant_id, company_id FROM assignments;
    DROP TABLE assignments;
    ALTER TABLE companies ADD COLUMN weekend_only INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE history ADD COLUMN team TEXT NOT NULL DEFAULT '';
    """,
    # 3: o histórico guarda o modo de abertura usado.
    """
    ALTER TABLE history ADD COLUMN mode TEXT NOT NULL DEFAULT '';
    """,
]


def connect(path: Path | str) -> sqlite3.Connection:
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    version = conn.execute("PRAGMA user_version").fetchone()[0]
    if version > len(MIGRATIONS):
        conn.close()
        raise RuntimeError("O banco foi criado por uma versão mais nova do programa.")
    if 0 < version < len(MIGRATIONS) and str(path) != ":memory:":
        copy = sqlite3.connect(f"{path}.v{version}.bak")  # cópia antes de atualizar
        conn.backup(copy)
        copy.close()
    for number, script in enumerate(MIGRATIONS[version:], start=version + 1):
        conn.executescript(f"BEGIN;{script}PRAGMA user_version = {number};COMMIT;")
    return conn
