"""Tray app para controlar a smart lamp RGB Positivo (Tuya) pela rede local.

Config em ~/.config/lampada/config.json:
    {"dev_id": "...", "ip": "192.168.0.50", "local_key": "...", "version": 3.3}
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

import tinytuya
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QIcon, QPainter, QPixmap
from PyQt6.QtWidgets import QApplication, QColorDialog, QMenu, QSystemTrayIcon

CONFIG = Path.home() / ".config" / "lampada" / "config.json"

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

# Estado local (a lâmpada não é consultada; se você mexer pelo celular, o ícone pode divergir)
state = {"on": None, "mode": "white", "temp": 0, "rgb": (255, 255, 255), "level": 100}


class FakeLamp:
    """Lâmpada de mentira para desenvolver sem o dispositivo: só registra as chamadas."""

    def __getattr__(self, name):
        def call(*args, **kwargs):
            params = ", ".join([*map(repr, args), *(f"{k}={v!r}" for k, v in kwargs.items())])
            print(f"[fake] {name}({params})", file=sys.stderr)
            return {}

        return call


def load_lamp():
    if "--fake" in sys.argv:
        return FakeLamp()
    try:
        cfg = json.loads(CONFIG.read_text())
    except FileNotFoundError:
        sys.exit(f"Config não encontrada: {CONFIG} (use --fake para rodar sem a lâmpada)")
    lamp = tinytuya.BulbDevice(
        dev_id=cfg["dev_id"],
        address=cfg["ip"],
        local_key=cfg["local_key"],
        version=float(cfg.get("version", 3.3)),
    )
    lamp.set_socketTimeout(3)
    return lamp


lamp = load_lamp()
worker = ThreadPoolExecutor(max_workers=1)  # serializa os comandos e não trava a UI


def run(fn, *args, **kwargs):
    def job():
        try:
            res = fn(*args, **kwargs)
            if isinstance(res, dict) and "Error" in res:
                print(f"erro da lâmpada: {res['Error']}", file=sys.stderr)
        except Exception as exc:  # noqa: BLE001
            print(f"erro ao falar com a lâmpada: {exc}", file=sys.stderr)

    worker.submit(job)


def push():
    """Envia o estado atual (modo, cor/temperatura, brilho) para a lâmpada."""
    if state["on"] is not True:
        run(lamp.turn_on)
        state["on"] = True
    level = state["level"]
    if state["mode"] == "white":
        run(lamp.set_white_percentage, brightness=level, colourtemp=state["temp"])
    else:
        r, g, b = (round(c * level / 100) for c in state["rgb"])
        run(lamp.set_colour, r, g, b)
    refresh()


def toggle():
    if state["on"] is True:
        state["on"] = False
        run(lamp.turn_off)
        refresh()
    else:
        push()


def set_white(temp):
    state.update(mode="white", temp=temp)
    push()


def set_color(rgb):
    state.update(mode="color", rgb=rgb)
    push()


def set_level(level):
    state["level"] = level
    push()


def pick_color():
    color = QColorDialog.getColor(QColor(*state["rgb"]), None, "Escolher cor")
    if color.isValid():
        set_color((color.red(), color.green(), color.blue()))


def current_color():
    if not state["on"]:
        return QColor(120, 120, 120)
    if state["mode"] == "color":
        return QColor(*state["rgb"])
    t = state["temp"] / 100  # quente (255,180,107) -> frio (200,220,255)
    return QColor(round(255 - 55 * t), round(180 + 40 * t), round(107 + 148 * t))


def make_icon():
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(current_color())
    p.drawEllipse(6, 6, 52, 52)
    p.end()
    return QIcon(pm)


def refresh():
    tray.setIcon(make_icon())


def add(menu, text, fn):
    action = menu.addAction(text)
    action.triggered.connect(lambda _checked=False: fn())


app = QApplication(sys.argv)
app.setQuitOnLastWindowClosed(False)

if not QSystemTrayIcon.isSystemTrayAvailable():
    print(
        "Aviso: bandeja do sistema indisponível. No GNOME, instale e ative a extensão AppIndicator.",
        file=sys.stderr,
    )

tray = QSystemTrayIcon()
tray.setToolTip("Lâmpada Positivo")

menu = QMenu()
add(menu, "Ligar / Desligar", toggle)
menu.addSeparator()

whites_menu = menu.addMenu("Branco")
for name, temp in WHITES.items():
    add(whites_menu, name, partial(set_white, temp))

colors_menu = menu.addMenu("Cores")
for name, rgb in COLORS.items():
    add(colors_menu, name, partial(set_color, rgb))
colors_menu.addSeparator()
add(colors_menu, "Escolher cor…", pick_color)

level_menu = menu.addMenu("Brilho")
for level in LEVELS:
    add(level_menu, f"{level}%", partial(set_level, level))

menu.addSeparator()
add(menu, "Sair", app.quit)

tray.setContextMenu(menu)
tray.activated.connect(
    lambda reason: toggle() if reason == QSystemTrayIcon.ActivationReason.Trigger else None
)
refresh()
tray.show()
sys.exit(app.exec())