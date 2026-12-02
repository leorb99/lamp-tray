import gzip
import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PyQt6.QtWidgets")
pytest.importorskip("PyQt6.QtSvg")

from PyQt6.QtCore import QRectF  # noqa: E402
from PyQt6.QtGui import QColor, QImage, QPainter, QPalette  # noqa: E402

from lamp_tray import theme  # noqa: E402

# fundo mínimo no formato dos temas do Plasma: cantos/bordas de 6 px, centro 85% opaco
SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="44" height="44">
  <defs><style type="text/css" id="current-color-scheme">
    .ColorScheme-Background { color:#eff0f1; }
  </style></defs>
  {parts}
  <rect id="hint-top-margin" width="4" height="3" x="0" y="0" style="fill:none"/>
</svg>"""
PARTS = {
    "topleft": (0, 0, 6, 6),
    "top": (6, 0, 32, 6),
    "topright": (38, 0, 6, 6),
    "left": (0, 6, 6, 32),
    "center": (6, 6, 32, 32),
    "right": (38, 6, 6, 32),
    "bottomleft": (0, 38, 6, 6),
    "bottom": (6, 38, 32, 6),
    "bottomright": (38, 38, 6, 6),
}


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture
def dirs(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_DATA_DIRS", str(tmp_path / "system"))
    return tmp_path


def install(base, name, variant="translucent/dialogs/background.svgz"):
    rects = "".join(
        f'<rect id="{part}" x="{x}" y="{y}" width="{w}" height="{h}"'
        ' class="ColorScheme-Background" style="fill:currentColor;opacity:0.85"/>'
        for part, (x, y, w, h) in PARTS.items()
    )
    path = base / "plasma/desktoptheme" / name / variant
    path.parent.mkdir(parents=True)
    path.write_bytes(gzip.compress(SVG.replace("{parts}", rects).encode()))
    return path


def test_sem_tema_do_plasma_nao_ha_moldura(dirs, app):
    assert theme.find_dialog_svg() is None
    assert theme.dialog_frame(app.palette()) is None


def test_usa_o_tema_configurado_e_prefere_o_translucido(dirs):
    install(dirs / "system", "default")
    install(dirs / "data", "meu", variant="dialogs/background.svgz")
    wanted = install(dirs / "data", "meu")
    (dirs / "config").mkdir()
    (dirs / "config/plasmarc").write_text("[Theme]\nname=meu\n")
    assert theme.find_dialog_svg() == wanted


def test_tema_sem_fundo_cai_no_padrao(dirs):
    wanted = install(dirs / "system", "default", variant="dialogs/background.svgz")
    (dirs / "config").mkdir()
    (dirs / "config/plasmarc").write_text("[Theme]\nname=incompleto\n")
    assert theme.find_dialog_svg() == wanted


def test_moldura_pinta_com_a_cor_da_paleta_e_translucida(dirs, app):
    install(dirs / "system", "default")
    palette = QPalette(app.palette())
    palette.setColor(QPalette.ColorRole.Window, QColor("#202326"))
    frame = theme.dialog_frame(palette)
    assert frame is not None
    margins = frame.margins()
    assert (margins.left(), margins.top()) == (6, 3)  # borda / dica do tema

    image = QImage(80, 50, QImage.Format.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    frame.paint(painter, QRectF(0, 0, 80, 50))
    painter.end()
    for x, y in ((40, 25), (2, 2), (78, 48)):
        color = image.pixelColor(x, y)
        assert color.name() == "#202326"
        assert 200 < color.alpha() < 230  # 85% opaco
