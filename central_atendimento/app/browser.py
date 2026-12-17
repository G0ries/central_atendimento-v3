"""Localiza o navegador e abre as abas, sem automação nem acesso às sessões."""
import os
import shutil
import subprocess
import sys
import webbrowser
from pathlib import Path

BROWSERS = {
    "chrome": "Google Chrome",
    "edge": "Microsoft Edge",
    "brave": "Brave",
    "firefox": "Mozilla Firefox",
    "default": "Navegador padrão do sistema",
    "custom": "Outro (informar caminho)",
}
CHROMIUM = {"chrome", "edge", "brave"}

_WINDOWS = {
    "chrome": r"Google\Chrome\Application\chrome.exe",
    "edge": r"Microsoft\Edge\Application\msedge.exe",
    "brave": r"BraveSoftware\Brave-Browser\Application\brave.exe",
    "firefox": r"Mozilla Firefox\firefox.exe",
}
_MAC = {
    "chrome": "Google Chrome.app/Contents/MacOS/Google Chrome",
    "edge": "Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "brave": "Brave Browser.app/Contents/MacOS/Brave Browser",
    "firefox": "Firefox.app/Contents/MacOS/firefox",
}
_LINUX = {
    "chrome": ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser"],
    "edge": ["microsoft-edge", "microsoft-edge-stable"],
    "brave": ["brave-browser", "brave"],
    "firefox": ["firefox"],
}


class BrowserError(RuntimeError):
    pass


def find_executable(browser: str, custom_path: str = "") -> str | None:
    if browser == "custom":
        return custom_path if custom_path and Path(custom_path).is_file() else None
    if browser not in _LINUX:
        return None
    if sys.platform == "win32":
        for var in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA"):
            base = os.environ.get(var)
            if base and (path := Path(base) / _WINDOWS[browser]).is_file():
                return str(path)
        return None
    if sys.platform == "darwin":
        for base in (Path("/Applications"), Path.home() / "Applications"):
            if (path := base / _MAC[browser]).is_file():
                return str(path)
        return None
    return next((found for name in _LINUX[browser] if (found := shutil.which(name))), None)


def build_command(browser: str, executable: str, urls: list[str], profile: str = "") -> list[str]:
    if browser == "firefox":
        return [executable] + [arg for url in urls for arg in ("--new-tab", url)]
    command = [executable]
    if profile and browser in CHROMIUM:
        command.append(f"--profile-directory={profile}")
    return command + urls


class Opener:
    def __init__(self, browser: str, custom_path: str = ""):
        self.browser = browser
        self.executable = None
        self.warning = ""
        if browser != "default":
            self.executable = find_executable(browser, custom_path)
            if not self.executable:
                self.warning = (f"{BROWSERS.get(browser, browser)} não foi encontrado. "
                                "Será usado o navegador padrão do sistema, sem perfis.")

    def open(self, urls: list[str], profile: str = "") -> None:
        """Levanta BrowserError se o pedido não puder ser entregue ao navegador."""
        try:
            if self.executable:
                subprocess.Popen(
                    build_command(self.browser, self.executable, urls, profile),
                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
                return
            for url in urls:
                if not webbrowser.open_new_tab(url):
                    raise BrowserError("Nenhum navegador respondeu.")
        except (OSError, webbrowser.Error) as error:
            raise BrowserError(str(error)) from error
