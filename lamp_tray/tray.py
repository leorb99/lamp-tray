"""Ícone e menu da bandeja (Qt)."""

from functools import partial

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import QColorDialog, QMenu, QSystemTrayIcon

from .controller import LampController
from .state import display_color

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


def make_icon(rgb) -> QIcon:
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(*rgb))
    p.drawEllipse(6, 6, 52, 52)
    p.end()
    return QIcon(pm)


class Tray(QSystemTrayIcon):
    def __init__(self, controller: LampController, on_quit):
        super().__init__()
        self.controller = controller
        controller.on_change = self.refresh
        self.setToolTip("Lâmpada Positivo")
        self.setContextMenu(self._build_menu(on_quit))
        self.activated.connect(self._on_activated)
        self.refresh()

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

    def refresh(self) -> None:
        self.setIcon(make_icon(display_color(self.controller.state)))


def _add(menu: QMenu, text: str, fn) -> None:
    action = menu.addAction(text)
    action.triggered.connect(lambda _checked=False: fn())
