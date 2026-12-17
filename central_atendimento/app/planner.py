"""Decide o que abrir. Não depende de interface nem de navegador."""
from dataclasses import dataclass, field

from .models import Company
from .validators import url_key


@dataclass
class Batch:
    company: str
    profile: str
    links: list[tuple[str, str]]  # (tipo, url)

    @property
    def urls(self) -> list[str]:
        return [url for _, url in self.links]


@dataclass
class Plan:
    batches: list[Batch] = field(default_factory=list)
    companies: list[str] = field(default_factory=list)
    shared: list[str] = field(default_factory=list)
    without_links: list[str] = field(default_factory=list)
    duplicates_removed: int = 0
    not_today: list[str] = field(default_factory=list)

    @property
    def tab_count(self) -> int:
        return sum(len(b.links) for b in self.batches)


def build_plan(companies: list[Company], distribution: dict[int, set[int]],
               dedupe: bool = True, order: str = "manual", special_day: bool = True) -> Plan:
    """`distribution` é a divisão da equipe (atendente -> empresas); `companies`
    chega na ordem manual. `special_day` indica fim de semana ou feriado."""
    plan = Plan()
    if order == "alphabetical":
        companies = sorted(companies, key=lambda c: c.name.casefold())
    seen: set[tuple[str, str]] = set()
    for company in companies:
        owners = [a for a, ids in distribution.items() if company.id in ids]
        if not owners:
            continue
        if company.weekend_only and not special_day:
            plan.not_today.append(company.name)
            continue
        plan.companies.append(company.name)
        if len(owners) > 1:
            plan.shared.append(company.name)
        automatic = [l for l in company.links if l.auto_open]
        if not automatic:
            plan.without_links.append(company.name)
            continue
        for _ in range(1 if dedupe else len(owners)):
            links = []
            for link in automatic:
                key = (company.chrome_profile.casefold(), url_key(link.url))
                if dedupe and key in seen:
                    plan.duplicates_removed += 1
                    continue
                seen.add(key)
                links.append((link.kind, link.url))
            if links:
                plan.batches.append(Batch(company.name, company.chrome_profile, links))
    return plan


# ---------- modos de abertura ----------
MODES = {"team": "Equipe completa", "mine": "Somente minhas empresas", "custom": "Personalizado"}
SHORT_MODES = {"team": "Equipe completa", "mine": "Minhas empresas", "custom": "Personalizado"}

Pair = tuple[int, int]  # (atendente, empresa)


def scope_for(mode: str, members: dict[int, set[int]], operator: int | None) -> dict[int, set[int]]:
    """De quais atendentes vêm as empresas oferecidas. Nunca altera `members`.
    No modo 'mine' o operador precisa estar na equipe; senão nada é oferecido."""
    if mode == "mine":
        return {operator: set(members[operator])} if operator in members else {}
    return {a: set(ids) for a, ids in members.items()}


def default_checked(mode: str, scope: dict[int, set[int]]) -> set[Pair]:
    """Marcação inicial: tudo, exceto no modo personalizado, em que o usuário escolhe."""
    if mode == "custom":
        return set()
    return {(a, c) for a, ids in scope.items() for c in ids}


def effective_distribution(scope: dict[int, set[int]], checked: set[Pair]) -> dict[int, set[int]]:
    """O que de fato será aberto: o escopo restrito às empresas marcadas."""
    return {a: {c for c in ids if (a, c) in checked} for a, ids in scope.items()}


@dataclass
class Summary:
    mode: str
    attendants: list[str]
    operator: str | None
    selected: dict[str, list[str]]  # atendente -> empresas marcadas
    unselected: list[str]           # oferecidas, mas desmarcadas
    out_of_scope: list[str]         # de outros atendentes (modo 'mine')
    not_today: list[str]
    without_links: list[str]
    shared: list[str]
    companies: int
    links: int
    duplicates_removed: int


def summarize(mode: str, names: dict[int, str], companies: list[Company], members: dict[int, set[int]],
              scope: dict[int, set[int]], checked: set[Pair], plan: Plan,
              operator: int | None = None) -> Summary:
    """`companies` vem na ordem em que devem ser listadas."""
    selected: dict[str, list[str]] = {}
    picked: set[int] = set()
    for a in sorted(scope, key=lambda x: names[x].casefold()):
        chosen = [c for c in companies if c.id in scope[a] and (a, c.id) in checked]
        selected[names[a]] = [c.name for c in chosen]
        picked |= {c.id for c in chosen}
    offered = set().union(*scope.values()) if scope else set()
    everyone = set().union(*members.values()) if members else set()
    return Summary(
        mode=mode,
        attendants=sorted((names[a] for a in members), key=str.casefold),
        operator=names.get(operator) if mode == "mine" else None,
        selected=selected,
        unselected=[c.name for c in companies if c.id in offered - picked],
        out_of_scope=[c.name for c in companies if c.id in everyone - offered],
        not_today=plan.not_today, without_links=plan.without_links, shared=plan.shared,
        companies=len(plan.companies), links=plan.tab_count, duplicates_removed=plan.duplicates_removed,
    )
