"""Ícone e menu da bandeja (Qt)."""

import contextlib
from functools import partial

from PyQt6.QtCore import QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QColorDialog, QMenu, QSystemTrayIcon

from .controller import LampController
from .state import OFF_COLOR, display_color

COLORS = {
    "Vermelho": (255, 0, 0),
    "Laranja": (255, 110, 0),
    "Amarelo": (255, 220, 0),
    "Verde": (0, 255, 0),
    "Ciano": (0, 220, 255),
    "Azul": (0, 60, 255),
    "Roxo": (150, 0, 255),
    "Rosa": (255, 60, 160),
}
WHITES = {"Branco quente": 0, "Branco neutro": 50, "Branco frio": 100}
LEVELS = (10, 25, 50, 75, 100)
TITLE = "Lâmpada Positivo"


def make_icon(rgb, offline: bool = False) -> QIcon:
    """Círculo cheio na cor da lâmpada; offline, só o contorno cinza."""
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    if offline:
        p.setPen(QPen(QColor(*OFF_COLOR), 6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(9, 9, 46, 46)
    else:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(*rgb))
        p.drawEllipse(6, 6, 52, 52)
    p.end()
    return QIcon(pm)


class _StatusBridge(QObject):
    """Leva as respostas de status da thread do Runner para a thread da UI."""

    received = pyqtSignal(int, object)


class Tray(QSystemTrayIcon):
    def __init__(self, controller: LampController, on_quit):
        super().__init__()
        self.controller = controller
        controller.on_change = self.refresh
        self.setContextMenu(self._build_menu(on_quit))
        self.activated.connect(self._on_activated)

        self._bridge = _StatusBridge()
        self._bridge.received.connect(self._on_status)
        self._poll_timer = QTimer(singleShot=True)
        self._poll_timer.timeout.connect(self._poll)

        self.refresh()
        self._poll()

    def _build_menu(self, on_quit) -> QMenu:
        c = self.controller
        # o menu precisa de um dono no Python, senão é coletado
        self._menu = menu = QMenu()
        _add(menu, "Ligar / Desligar", c.toggle)
        menu.addSeparator()

        whites = menu.addMenu("Branco")
        for name, temp in WHITES.items():
            _add(whites, name, partial(c.set_white, temp))

        colors = menu.addMenu("Cores")
        for name, rgb in COLORS.items():
            _add(colors, name, partial(c.set_color, rgb))
        colors.addSeparator()
        _add(colors, "Escolher cor…", self._pick_color)

        levels = menu.addMenu("Brilho")
        for level in LEVELS:
            _add(levels, f"{level}%", partial(c.set_level, level))

        menu.addSeparator()
        _add(menu, "Sair", on_quit)
        return menu

    def _pick_color(self) -> None:
        color = QColorDialog.getColor(QColor(*self.controller.state.rgb), None, "Escolher cor")
        if color.isValid():
            self.controller.set_color((color.red(), color.green(), color.blue()))

    def _on_activated(self, reason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.controller.toggle()

    def _poll(self) -> None:
        self.controller.request_status(self._deliver)

    def _deliver(self, generation: int, response: object) -> None:
        # roda na thread do Runner: só emite o signal.
        # RuntimeError = o app já fechou e o objeto do Qt foi destruído
        with contextlib.suppress(RuntimeError):
            self._bridge.received.emit(generation, response)

    def _on_status(self, generation: int, response: object) -> None:
        self.controller.apply_status(generation, response)
        self._poll_timer.start(round(self.controller.next_poll_delay() * 1000))

    def refresh(self) -> None:
        state = self.controller.state
        offline = state.online is False
        self.setIcon(make_icon(display_color(state), offline=offline))
        self.setToolTip(f"{TITLE} (sem conexão)" if offline else TITLE)


def _add(menu: QMenu, text: str, fn) -> None:
    action = menu.addAction(text)
    action.triggered.connect(lambda _checked=False: fn())
