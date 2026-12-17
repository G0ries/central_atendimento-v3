@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\pythonw.exe (
  py -3 -m venv .venv || python -m venv .venv
)
.venv\Scripts\python -c "import PySide6" 2>nul || .venv\Scripts\python -m pip install -r requirements.txt || (pause & exit /b 1)
start "" .venv\Scripts\pythonw main.py
