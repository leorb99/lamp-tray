"""Integração com o KWin (KDE Plasma): carrega o script que posiciona a janelinha.

Fora do KDE (ou se o KWin recusar) não faz nada: a janela abre onde o compositor decidir.
"""

import logging
from importlib.resources import files

from PyQt6.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage

log = logging.getLogger(__name__)

PLUGIN = "lamp-tray"
SERVICE = "org.kde.KWin"


def _scripting() -> QDBusInterface | None:
    iface = QDBusInterface(
        SERVICE, "/Scripting", "org.kde.kwin.Scripting", QDBusConnection.sessionBus()
    )
    return iface if iface.isValid() else None


def load_place_script() -> bool:
    iface = _scripting()
    if iface is None:
        log.debug("KWin não encontrado; a janelinha não será posicionada")
        return False
    iface.call("unloadScript", PLUGIN)  # sobra de uma execução anterior que não fechou direito
    path = str(files("lamp_tray") / "kwin_place.js")
    reply = iface.call("loadScript", path, PLUGIN)
    if reply.type() == QDBusMessage.MessageType.ErrorMessage or not reply.arguments():
        log.warning("KWin recusou o script de posição: %s", reply.errorMessage())
        return False
    script_id = reply.arguments()[0]
    if script_id < 0:
        log.warning("KWin recusou o script de posição (id %s)", script_id)
        return False
    script = QDBusInterface(
        SERVICE,
        f"/Scripting/Script{script_id}",
        "org.kde.kwin.Script",
        QDBusConnection.sessionBus(),
    )
    script.call("run")
    log.debug("script de posição carregado no KWin (id %s)", script_id)
    return True


def unload_place_script() -> None:
    iface = _scripting()
    if iface is not None:
        iface.call("unloadScript", PLUGIN)
