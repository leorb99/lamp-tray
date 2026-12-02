"""Fundo da janelinha igual ao dos popups da bandeja do Plasma.

Usa o mesmo SVG do tema do Plasma (`dialogs/background.svgz`, na versão translúcida quando
existe), pintado com as cores do esquema atual. Fora do Plasma não acha o tema e devolve None:
a janela fica com o fundo normal do estilo.
"""

import configparser
import gzip
import logging
import os
import re
from pathlib import Path

from PyQt6.QtCore import QByteArray, QMargins, QRectF
from PyQt6.QtGui import QPainter, QPalette
from PyQt6.QtSvg import QSvgRenderer

log = logging.getLogger(__name__)

# as mesmas variantes que o Plasma usa: translúcida com compositor, senão a normal
VARIANTS = ("translucent/dialogs/background.svgz", "dialogs/background.svgz")

# classes de cor dos SVGs do Plasma -> papel na paleta do Qt
COLOR_CLASSES = {
    "ColorScheme-Text": QPalette.ColorRole.WindowText,
    "ColorScheme-Background": QPalette.ColorRole.Window,
    "ColorScheme-Highlight": QPalette.ColorRole.Highlight,
    "ColorScheme-HighlightedText": QPalette.ColorRole.HighlightedText,
    "ColorScheme-ViewText": QPalette.ColorRole.Text,
    "ColorScheme-ViewBackground": QPalette.ColorRole.Base,
    "ColorScheme-ButtonText": QPalette.ColorRole.ButtonText,
    "ColorScheme-ButtonBackground": QPalette.ColorRole.Button,
}

STYLE_BLOCK = re.compile(r'(<style[^>]*id="current-color-scheme"[^>]*>).*?(</style>)', re.S)


def _config_home() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")


def _data_dirs() -> list[Path]:
    home = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
    dirs = os.environ.get("XDG_DATA_DIRS") or "/usr/local/share:/usr/share"
    return [home, *(Path(d) for d in dirs.split(":") if d)]


def theme_name() -> str:
    """Nome do tema do Plasma em uso ("default" é o Breeze)."""
    config = configparser.ConfigParser(strict=False, interpolation=None)
    try:
        config.read(_config_home() / "plasmarc", encoding="utf-8")
    except (configparser.Error, UnicodeDecodeError):
        return "default"
    return config.get("Theme", "name", fallback="default") or "default"


def find_dialog_svg() -> Path | None:
    """Arquivo do fundo de diálogo do tema atual (ou do padrão, se o tema não tiver)."""
    for name in dict.fromkeys((theme_name(), "default")):
        for base in _data_dirs():
            for variant in VARIANTS:
                path = base / "plasma/desktoptheme" / name / variant
                if path.is_file():
                    return path
    return None


def _colorize(svg: str, palette: QPalette) -> str:
    css = "".join(
        f".{cls} {{ color:{palette.color(role).name()}; stop-color:{palette.color(role).name()}; }}"
        for cls, role in COLOR_CLASSES.items()
    )
    if STYLE_BLOCK.search(svg):
        return STYLE_BLOCK.sub(lambda m: m.group(1) + css + m.group(2), svg, count=1)
    return svg


class DialogFrame:
    """Moldura em 9 partes (cantos, bordas e centro) desenhada a partir do SVG do tema."""

    def __init__(self, renderer: QSvgRenderer):
        self._svg = renderer

    def _size(self, element: str):
        if not self._svg.elementExists(element):
            return None
        return self._svg.boundsOnElement(element).size()

    def _border(self, side: str) -> float:
        size = self._size(side)
        if size is None:
            return 0
        return size.width() if side in ("left", "right") else size.height()

    def margins(self) -> QMargins:
        """Espaço que o conteúdo deve deixar nas bordas (as dicas do tema, ou a própria borda)."""
        values = []
        for side in ("left", "top", "right", "bottom"):
            hint = self._size(f"hint-{side}-margin")
            if hint is not None:
                value = hint.width() if side in ("left", "right") else hint.height()
            else:
                value = self._border(side)
            values.append(round(value))
        return QMargins(*values)

    def paint(self, painter: QPainter, rect: QRectF) -> None:
        left, top = self._border("left"), self._border("top")
        right, bottom = self._border("right"), self._border("bottom")
        xs = (rect.left(), rect.left() + left, rect.right() + 1 - right, rect.right() + 1)
        ys = (rect.top(), rect.top() + top, rect.bottom() + 1 - bottom, rect.bottom() + 1)
        rows = (("topleft", "top", "topright"), ("left", "center", "right"))
        rows += (("bottomleft", "bottom", "bottomright"),)
        for row, names in enumerate(rows):
            for col, name in enumerate(names):
                target = QRectF(xs[col], ys[row], xs[col + 1] - xs[col], ys[row + 1] - ys[row])
                if target.width() > 0 and target.height() > 0 and self._svg.elementExists(name):
                    self._svg.render(painter, name, target)


def dialog_frame(palette: QPalette) -> DialogFrame | None:
    """A moldura de diálogo do tema do Plasma com as cores da paleta, ou None fora do Plasma."""
    path = find_dialog_svg()
    if path is None:
        return None
    try:
        data = path.read_bytes()
        if data[:2] == b"\x1f\x8b":  # .svgz
            data = gzip.decompress(data)
        svg = data.decode("utf-8")
    except (OSError, EOFError, UnicodeDecodeError):
        log.debug("não foi possível ler %s", path, exc_info=True)
        return None
    renderer = QSvgRenderer(QByteArray(_colorize(svg, palette).encode()))
    if not renderer.isValid() or not renderer.elementExists("center"):
        log.debug("fundo do tema inválido: %s", path)
        return None
    log.debug("fundo da janelinha: %s", path)
    return DialogFrame(renderer)
