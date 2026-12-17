from dataclasses import dataclass, field

LINK_KINDS = ["Atendimento", "Financeiro", "Painel técnico", "Outro"]


@dataclass
class Attendant:
    id: int | None
    name: str


@dataclass
class Link:
    kind: str
    url: str
    auto_open: bool = True


@dataclass
class Company:
    id: int | None
    name: str
    links: list[Link] = field(default_factory=list)
    login_hint: str = ""
    notes: str = ""
    chrome_profile: str = ""
    weekend_only: bool = False


@dataclass
class Team:
    id: int | None
    name: str
    # atendente -> empresas; as chaves definem a composição da equipe
    members: dict[int, set[int]] = field(default_factory=dict)
