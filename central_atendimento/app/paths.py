"""Localização dos dados do usuário (fora da pasta do programa)."""
import os
import sys
from pathlib import Path


def data_dir() -> Path:
    custom = os.environ.get("CENTRAL_DATA_DIR")
    if custom:
        base = Path(custom)
    elif sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home())) / "CentralAtendimento"
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "CentralAtendimento"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "central-atendimento"
    base.mkdir(parents=True, exist_ok=True)
    return base


def database_path() -> Path:
    return data_dir() / "central.db"
