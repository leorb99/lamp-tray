"""Abrir o app junto com a sessão: um .desktop em ~/.config/autostart (padrão XDG).

O app sempre abre com a sessão: `ensure()` roda a cada início e mantém o arquivo em dia.
"""

import os
import sys
from pathlib import Path

FILENAME = "lamp-tray.desktop"

# caracteres que obrigam a pôr o argumento entre aspas no Exec= (especificação Desktop Entry)
_RESERVED = set(" \t\n\"'\\><~|&;$*?#()`")


def autostart_dir() -> Path:
    config_home = os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(config_home) / "autostart"


def desktop_file() -> Path:
    return autostart_dir() / FILENAME


def is_enabled() -> bool:
    return desktop_file().is_file()


def command() -> list[str]:
    """Comando que abre o app com o mesmo Python (e venv) em uso agora."""
    return [sys.executable, "-m", "lamp_tray"]


def quote_exec_arg(arg: str) -> str:
    if not arg or any(ch in _RESERVED for ch in arg):
        escaped = "".join("\\" + ch if ch in '"`$\\' else ch for ch in arg)
        return f'"{escaped}"'
    return arg


def desktop_entry(cmd: list[str]) -> str:
    exec_line = " ".join(quote_exec_arg(a) for a in cmd).replace("%", "%%")
    return (
        "[Desktop Entry]\n"
        "Type=Application\n"
        "Name=Lâmpada Positivo\n"
        "Comment=Controle da lâmpada na bandeja do sistema\n"
        f"Exec={exec_line}\n"
        "Terminal=false\n"
        "X-GNOME-Autostart-enabled=true\n"
    )


def enable() -> None:
    path = desktop_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(desktop_entry(command()))


def disable() -> None:
    desktop_file().unlink(missing_ok=True)


def set_enabled(enabled: bool) -> None:
    enable() if enabled else disable()


def ensure() -> bool:
    """Cria o .desktop ou atualiza o comando (por exemplo, se o venv mudou). True se escreveu."""
    path = desktop_file()
    wanted = desktop_entry(command())
    try:
        if path.read_text() == wanted:
            return False
    except (OSError, UnicodeDecodeError):
        pass
    enable()
    return True
