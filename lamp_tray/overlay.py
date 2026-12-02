"""Janelinha aberta pelo clique no ícone: liga/desliga, brilho (com rolagem), brancos e cores."""

import logging
from functools import partial

from PyQt6.QtCore import QEvent, QMargins, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QIcon, QPainter
from PyQt6.QtWidgets import (
    QColorDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from . import theme
from .controller import LampController
from .presets import COLORS, TITLE, WHITES, current_color, current_white, status_text

log = logging.getLogger(__name__)

WHEEL_STEP = 5  # % de brilho por "clique" da rodinha
DEBOUNCE_MS = 200  # espera parar de rolar/arrastar antes de mandar o brilho para a lâmpada
MIN_LEVEL = 1  # o mínimo da lâmpada (DPS 22 = 10 de 1000)
PADDING = QMargins(10, 8, 10, 8)  # além das margens do tema


class Overlay(QWidget):
    closed = pyqtSignal()

    def __init__(self, controller: LampController, on_quit):
        super().__init__(
            None,
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.Tool
            | Qt.WindowType.WindowStaysOnTopHint,
        )
        self.controller = controller
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(TITLE)
        self._picking = False
        self._wheel_rest = 0
        self._pending_level: int | None = None
        self._debounce = QTimer(self, singleShot=True, interval=DEBOUNCE_MS)
        self._debounce.timeout.connect(self._send_level)

        # fundo do tema do Plasma (translúcido, cantos arredondados), como os popups da bandeja
        self._frame = theme.dialog_frame(self.palette())
        root = QVBoxLayout(self)
        margins = QMargins(PADDING)
        if self._frame is not None:
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
            margins = margins + self._frame.margins()
        root.setContentsMargins(margins)
        root.setSpacing(10)

        # título, estado e liga/desliga
        header = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(0)
        title = QLabel(TITLE)
        font = QFont(title.font())
        font.setPointSizeF(font.pointSizeF() * 1.35)  # cabeçalho dos popups do Plasma
        title.setFont(font)
        self._status = QLabel()
        self._status.setEnabled(False)  # cor secundária do tema
        titles.addWidget(title)
        titles.addWidget(self._status)
        header.addLayout(titles, 1)
        self._power = QPushButton()
        self._power.setCheckable(True)
        self._power.clicked.connect(lambda: controller.toggle())
        header.addWidget(self._power)
        root.addLayout(header)
        line = QFrame()  # traço discreto sob o cabeçalho, como nos popups do Plasma
        line.setFixedHeight(1)
        r, g, b, _ = self.palette().windowText().color().getRgb()
        line.setStyleSheet(f"background: rgba({r}, {g}, {b}, 40);")
        root.addWidget(line)

        # brilho
        brightness = QHBoxLayout()
        icon = QIcon.fromTheme("brightness-high")
        brightness_icon = QLabel()
        brightness_icon.setToolTip("Brilho")
        if icon.isNull():
            brightness_icon.setText("Brilho")
        else:
            size = self.style().pixelMetric(self.style().PixelMetric.PM_SmallIconSize)
            brightness_icon.setPixmap(icon.pixmap(size))
        brightness.addWidget(brightness_icon)
        self._slider = QSlider(Qt.Orientation.Horizontal)
        # a rolagem sobre o slider segue a mesma regra da janela (passo e debounce)
        self._slider.installEventFilter(self)
        self._slider.setRange(MIN_LEVEL, 100)
        self._slider.valueChanged.connect(self._on_slider)
        brightness.addWidget(self._slider, 1)
        self._level_label = QLabel()
        self._level_label.setMinimumWidth(self._level_label.fontMetrics().horizontalAdvance("100%"))
        self._level_label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        brightness.addWidget(self._level_label)
        root.addLayout(brightness)

        # brancos
        whites = QHBoxLayout()
        self._whites = {}
        for name, temp in WHITES.items():
            button = QPushButton(name.removeprefix("Branco ").capitalize())
            button.setCheckable(True)
            button.clicked.connect(partial(controller.set_white, temp))
            whites.addWidget(button)
            self._whites[name] = button
        root.addLayout(whites)

        # cores
        colors = QGridLayout()
        colors.setSpacing(6)
        self._colors = {}
        for i, (name, rgb) in enumerate(COLORS.items()):
            button = _swatch(name, rgb)
            button.clicked.connect(partial(controller.set_color, rgb))
            colors.addWidget(button, 0, i)
            self._colors[name] = button
        custom = QToolButton()
        custom.setIcon(QIcon.fromTheme("color-picker"))
        if custom.icon().isNull():
            custom.setText("…")
        custom.setToolTip("Escolher cor")
        custom.setFixedSize(30, 30)
        custom.clicked.connect(self._pick_color)
        colors.addWidget(custom, 0, len(COLORS))
        root.addLayout(colors)

        # rodapé
        footer = QHBoxLayout()
        footer.addStretch(1)
        quit_button = QPushButton("Sair")
        quit_button.clicked.connect(on_quit)
        footer.addWidget(quit_button)
        root.addLayout(footer)

        self.sync()

    def paintEvent(self, event):
        if self._frame is None:
            super().paintEvent(event)
            return
        painter = QPainter(self)
        self._frame.paint(painter, QRectF(self.rect()))
        painter.end()

    # --- estado -> tela ---

    def sync(self) -> None:
        """Atualiza a janela com o estado do controlador."""
        state = self.controller.state
        self._status.setText(status_text(state) or "lendo a lâmpada…")
        self._power.setChecked(bool(state.on))
        self._power.setText("Desligar" if state.on else "Ligar")

        lit = bool(state.on)
        white, color = current_white(state), current_color(state)
        for name, button in self._whites.items():
            button.setChecked(lit and name == white)
        for name, button in self._colors.items():
            button.setChecked(lit and name == color)

        # não briga com o usuário enquanto ele arrasta ou rola
        if not self._slider.isSliderDown() and not self._debounce.isActive():
            self._show_level(state.level)

    def _show_level(self, level: int) -> None:
        self._slider.blockSignals(True)
        self._slider.setValue(level)
        self._slider.blockSignals(False)
        self._level_label.setText(f"{level}%")

    # --- brilho ---

    def _on_slider(self, value: int) -> None:
        self._queue_level(value)

    def eventFilter(self, obj, event):
        if obj is self._slider and event.type() == QEvent.Type.Wheel:
            self.wheelEvent(event)
            return True
        return super().eventFilter(obj, event)

    def wheelEvent(self, event):
        # acumula para touchpads, que mandam deltas pequenos
        self._wheel_rest += event.angleDelta().y()
        notches = int(self._wheel_rest / 120)
        if notches:
            self._wheel_rest -= notches * 120
            base = self._pending_level or self.controller.state.level
            self._queue_level(base + notches * WHEEL_STEP)
        event.accept()

    def _queue_level(self, level: int) -> None:
        level = max(MIN_LEVEL, min(100, level))
        self._pending_level = level
        self._show_level(level)
        self._debounce.start()

    def _send_level(self) -> None:
        level, self._pending_level = self._pending_level, None
        if level is not None and (
            level != self.controller.state.level or not self.controller.state.on
        ):
            self.controller.set_level(level)

    # --- outras ações ---

    def _pick_color(self) -> None:
        self._picking = True
        try:
            color = QColorDialog.getColor(QColor(*self.controller.state.rgb), self, "Escolher cor")
        finally:
            self._picking = False
        if color.isValid():
            self.controller.set_color((color.red(), color.green(), color.blue()))
        self.activateWindow()

    # --- fechar ---

    def changeEvent(self, event):
        # fecha ao clicar fora (a janela perde o foco), menos com o seletor de cor aberto.
        # O close é adiado: fechar dentro do próprio evento pode destruir a janela no meio dele.
        if event.type() == QEvent.Type.ActivationChange:
            log.debug("janelinha %s", "ativa" if self.isActiveWindow() else "perdeu o foco")
            if not self.isActiveWindow() and not self._picking:
                QTimer.singleShot(0, self.close)
        super().changeEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        if self._debounce.isActive():
            self._debounce.stop()
            self._send_level()
        self.closed.emit()
        super().closeEvent(event)


def _swatch(name: str, rgb) -> QToolButton:
    button = QToolButton()
    button.setToolTip(name)
    button.setCheckable(True)
    button.setFixedSize(30, 30)
    r, g, b = rgb
    button.setStyleSheet(
        f"QToolButton {{ background: rgb({r},{g},{b}); border-radius: 15px;"
        " border: 2px solid rgba(0,0,0,40); }"
        " QToolButton:checked { border: 3px solid palette(highlight); }"
    )
    return button
