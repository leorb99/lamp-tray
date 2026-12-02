"""Ícone e menu da bandeja (Qt)."""

import contextlib
import logging
import time
from functools import partial

from PyQt6.QtCore import QObject, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QIcon, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QColorDialog, QMenu, QSystemTrayIcon

from .controller import LampController
from .overlay import Overlay
from .presets import COLORS, WHITES, current_color, current_white, describe
from .state import OFF_COLOR, display_color

log = logging.getLogger(__name__)

REOPEN_GUARD = 0.3  # segundos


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
        self._on_quit = on_quit
        self._overlay: Overlay | None = None
        self._overlay_closed_at = 0.0
        self._closing: set[Overlay] = set()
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
        self._toggle_action = _add(menu, "Ligar", c.toggle)
        menu.addSeparator()

        whites = menu.addMenu("Branco")
        self._white_actions = {
            name: _add(whites, name, partial(c.set_white, temp), checkable=True)
            for name, temp in WHITES.items()
        }

        colors = menu.addMenu("Cores")
        self._color_actions = {
            name: _add(colors, name, partial(c.set_color, rgb), checkable=True)
            for name, rgb in COLORS.items()
        }
        colors.addSeparator()
        _add(colors, "Escolher cor…", self._pick_color)

        menu.addSeparator()
        _add(menu, "Sair", on_quit)
        return menu

    def _pick_color(self) -> None:
        color = QColorDialog.getColor(QColor(*self.controller.state.rgb), None, "Escolher cor")
        if color.isValid():
            self.controller.set_color((color.red(), color.green(), color.blue()))

    def _on_activated(self, reason) -> None:
        log.debug("clique no ícone: %s", reason)
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.toggle_overlay()
        elif reason == QSystemTrayIcon.ActivationReason.MiddleClick:
            # rodinha do mouse ou toque com 3 dedos no touchpad
            self.controller.toggle()

    def toggle_overlay(self) -> None:
        if self._overlay is not None:
            self._overlay.close()
            return
        # clicar no ícone com a janela aberta tira o foco dela, que fecha sozinha logo antes
        # deste clique chegar; sem isso, o mesmo clique a reabriria
        if time.monotonic() - self._overlay_closed_at < REOPEN_GUARD:
            return
        self._overlay = Overlay(self.controller, self._on_quit)
        self._overlay.closed.connect(self._on_overlay_closed)
        self._overlay.show()
        self._overlay.activateWindow()
        log.debug("janelinha aberta")

    def _on_overlay_closed(self) -> None:
        log.debug("janelinha fechada")
        # mantém a referência até o Qt destruir a janela (WA_DeleteOnClose): soltar a última
        # referência do Python aqui destruiria o objeto no meio do próprio closeEvent
        closing = self._overlay
        self._overlay = None
        self._closing.add(closing)
        closing.destroyed.connect(lambda: self._closing.discard(closing))
        self._overlay_closed_at = time.monotonic()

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
        self.setIcon(make_icon(display_color(state), offline=state.online is False))
        self.setToolTip(describe(state))

        self._toggle_action.setText("Desligar" if state.on else "Ligar")
        # sem marcação com a lâmpada desligada: o menu mostra o que está aceso
        lit = bool(state.on)
        white, color = current_white(state), current_color(state)
        for name, action in self._white_actions.items():
            action.setChecked(lit and name == white)
        for name, action in self._color_actions.items():
            action.setChecked(lit and name == color)
        if self._overlay is not None:
            self._overlay.sync()


def _add(menu: QMenu, text: str, fn, checkable: bool = False) -> QAction:
    action = menu.addAction(text)
    action.setCheckable(checkable)
    # o clique alterna a marcação sozinho; o refresh() chamado pela ação a corrige pelo estado
    action.triggered.connect(lambda _checked=False: fn())
    return action
