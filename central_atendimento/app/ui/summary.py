"""Resumo da abertura e janela de confirmação."""
import html

from PySide6.QtWidgets import QDialog, QTextBrowser, QVBoxLayout

from ..planner import MODES, Summary
from . import theme
from .widgets import button, label, row


def _names(items: list[str]) -> str:
    return html.escape(", ".join(items))


def summary_html(s: Summary) -> str:
    muted = f'color:{theme.colors()["muted"]}'
    out = [f'<p style="margin:0 0 6px 0"><span style="{muted}">Modo:</span> <b>{html.escape(MODES[s.mode])}</b></p>']
    who = _names(s.attendants) or "ninguém"
    operator = (f' &nbsp;·&nbsp; <span style="{muted}">operador:</span> <b>{html.escape(s.operator)}</b>'
                if s.operator else "")
    out.append(f'<p style="margin:0 0 6px 0"><span style="{muted}">Atendentes ({len(s.attendants)}):</span> '
               f'{who}{operator}</p>')
    out.append(f'<p style="margin:12px 0 4px 0; font-size:15px"><b>{s.companies} empresa(s)'
               f' &nbsp;·&nbsp; {s.links} link(s)</b></p>')
    for name, chosen in s.selected.items():
        if chosen:
            out.append(f'<p style="margin:3px 0"><b>{html.escape(name.upper())}</b> ({len(chosen)}): '
                       f'{_names(chosen)}</p>')
    if not s.companies:
        out.append(f'<p style="{muted}">Nenhuma empresa selecionada.</p>')
    for title, items in ((f"Não selecionadas ({len(s.unselected)})", s.unselected),
                         ("Fora do escopo (empresas de outros atendentes)", s.out_of_scope),
                         ("Não abrem hoje (só fim de semana e feriado)", s.not_today),
                         ("Sem link cadastrado", s.without_links),
                         ("Compartilhadas (abrem uma vez só)", s.shared)):
        if items:
            out.append(f'<p style="margin:9px 0 2px 0"><span style="{muted}">{html.escape(title)}:</span> '
                       f'{_names(items)}</p>')
    if s.duplicates_removed:
        out.append(f'<p style="margin:9px 0 2px 0"><span style="{muted}">Links repetidos ignorados:</span> '
                   f'{s.duplicates_removed}</p>')
    return "".join(out)


class ConfirmDialog(QDialog):
    def __init__(self, body_html: str, tab_count: int, over_limit: bool, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Confirmar abertura")
        self.resize(600, 580)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 20)
        layout.setSpacing(12)
        layout.addWidget(label("Revise antes de abrir", "title"))
        layout.addWidget(label(f"{tab_count} aba(s) serão abertas no navegador.", "muted"))
        view = QTextBrowser()
        view.setHtml(body_html)
        layout.addWidget(view, 1)
        if over_limit:
            layout.addWidget(label("Atenção: são muitas abas de uma vez e o computador pode ficar lento.", "warn"))
        ok = button("Confirmar e abrir", self.accept, "primary")
        ok.setDefault(True)
        footer = row(button("Voltar", self.reject), ok, stretch=False)
        footer.insertStretch(0)
        layout.addLayout(footer)
