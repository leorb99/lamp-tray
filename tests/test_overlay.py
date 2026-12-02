import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
QtWidgets = pytest.importorskip("PyQt6.QtWidgets")

from PyQt6.QtCore import QPoint, QPointF, Qt  # noqa: E402
from PyQt6.QtGui import QWheelEvent  # noqa: E402
from PyQt6.QtTest import QTest  # noqa: E402
from test_sync import SyncRunner  # noqa: E402

from lamp_tray import overlay as overlay_mod  # noqa: E402
from lamp_tray.controller import LampController  # noqa: E402
from lamp_tray.device import FakeLamp  # noqa: E402
from lamp_tray.overlay import Overlay  # noqa: E402
from lamp_tray.state import LampState  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QtWidgets.QApplication.instance() or QtWidgets.QApplication([])


@pytest.fixture(autouse=True)
def xdg(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))


@pytest.fixture
def lamp():
    return FakeLamp()


@pytest.fixture
def window(app, lamp):
    c = LampController(SyncRunner(lamp), state=LampState(on=True, online=True, level=50))
    w = Overlay(c, on_quit=lambda: None)
    c.on_change = w.sync
    yield w
    w._picking = True  # evita reentrância no close durante o teardown
    w.deleteLater()


def wheel(widget, notches=1, delta=120):
    for _ in range(notches):
        event = QWheelEvent(
            QPointF(10, 10),
            QPointF(10, 10),
            QPoint(0, 0),
            QPoint(0, delta),
            Qt.MouseButton.NoButton,
            Qt.KeyboardModifier.NoModifier,
            Qt.ScrollPhase.NoScrollPhase,
            False,
        )
        QtWidgets.QApplication.sendEvent(widget, event)


def sent(lamp):
    return [(name, args, kwargs) for name, args, kwargs in lamp.calls]


def test_rolagem_ajusta_o_brilho_e_envia_um_comando_so(window, lamp):
    wheel(window, notches=2)
    assert window._slider.value() == 60
    assert window._level_label.text() == "60%"
    assert lamp.calls == []  # ainda esperando parar de rolar
    QTest.qWait(overlay_mod.DEBOUNCE_MS + 100)
    assert sent(lamp) == [("set_white_percentage", (), {"brightness": 60, "colourtemp": 0})]


def test_rolagem_no_slider_tambem_vale_para_a_janela(window, lamp):
    wheel(window._slider, notches=1, delta=-120)
    QTest.qWait(overlay_mod.DEBOUNCE_MS + 100)
    assert window.controller.state.level == 45


def test_touchpad_acumula_deltas_pequenos(window):
    wheel(window, notches=3, delta=40)  # 3 x 40 = 1 clique
    assert window._slider.value() == 55


def test_brilho_fica_entre_o_minimo_e_100(window):
    wheel(window, notches=30)
    assert window._slider.value() == 100
    wheel(window, notches=40, delta=-120)
    assert window._slider.value() == overlay_mod.MIN_LEVEL


def test_leitura_da_lampada_nao_mexe_no_slider_durante_a_rolagem(window):
    wheel(window, notches=1)
    window.controller.state.level = 20  # chegou uma leitura antiga
    window.sync()
    assert window._slider.value() == 55


def test_botoes_de_branco_e_cor(window, lamp):
    window._whites["Branco frio"].click()
    assert window._whites["Branco frio"].isChecked()
    window._colors["Azul"].click()
    assert window._colors["Azul"].isChecked()
    assert not window._whites["Branco frio"].isChecked()
    assert [name for name, *_ in lamp.calls] == ["set_white_percentage", "set_hsv"]


def test_botao_de_energia(window, lamp):
    assert window._power.text() == "Desligar"
    window._power.click()
    assert window._power.text() == "Ligar"
    assert [name for name, *_ in lamp.calls] == ["turn_off"]


def test_fechar_com_rolagem_pendente_envia_o_brilho(window, lamp):
    wheel(window, notches=1)
    window.close()
    assert sent(lamp) == [("set_white_percentage", (), {"brightness": 55, "colourtemp": 0})]
