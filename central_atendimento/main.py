"""Ponto de entrada da Central de Atendimento."""
import logging
import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from app.database import connect
from app.paths import data_dir, database_path
from app.repository import Repository
from app.seed import seed_initial_teams
from app.ui.main_window import MainWindow
from app.ui.theme import ThemeManager


def main() -> int:
    qt = QApplication(sys.argv)
    qt.setApplicationName("Central de Atendimento")
    theme = ThemeManager(qt)
    try:
        logging.basicConfig(
            filename=data_dir() / "central.log", level=logging.INFO,
            format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8",
        )
        repo = Repository(connect(database_path()))
        theme.bind(repo)
        if repo.setting("seeded") != "1":  # só na primeira execução
            seed_initial_teams(repo)
    except Exception as error:  # sem banco não há o que mostrar
        logging.exception("Falha ao iniciar")
        QMessageBox.critical(None, "Erro ao iniciar", f"Não foi possível abrir o banco de dados:\n{error}")
        return 1

    def report(kind, value, trace):
        logging.error("Erro não tratado", exc_info=(kind, value, trace))
        QMessageBox.critical(None, "Erro inesperado", f"{value}\n\nDetalhes em central.log.")

    sys.excepthook = report
    window = MainWindow(repo, theme)
    window.show()
    return qt.exec()


if __name__ == "__main__":
    sys.exit(main())
