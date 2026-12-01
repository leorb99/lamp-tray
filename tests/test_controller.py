import logging

from conftest import sent

from lamp_tray.controller import LampController
from lamp_tray.device import Runner
from lamp_tray.state import LampState


def test_primeira_acao_liga_e_envia_o_estado(controller):
    controller.toggle()
    assert sent(controller) == [
        ("turn_on", (), {}),
        ("set_white_percentage", (), {"brightness": 100, "colourtemp": 0}),
    ]
    assert controller.state.on is True


def test_toggle_desliga_quando_ligada(runner):
    c = LampController(runner, state=LampState(on=True))
    c.toggle()
    assert sent(c) == [("turn_off", (), {})]
    assert c.state.on is False


def test_cor_com_brilho_escala_o_rgb(runner):
    c = LampController(runner, state=LampState(on=True))
    c.set_color((0, 60, 255))
    c.set_level(50)
    assert sent(c) == [
        ("set_colour", (0, 60, 255), {}),
        ("set_colour", (0, 30, 128), {}),
    ]


def test_branco_usa_temperatura_e_brilho(runner):
    c = LampController(runner, state=LampState(on=True, level=25))
    c.set_white(100)
    assert sent(c) == [("set_white_percentage", (), {"brightness": 25, "colourtemp": 100})]
    assert c.state.mode == "white"


def test_on_change_e_chamado_a_cada_acao(runner):
    changes = []
    c = LampController(runner, on_change=lambda: changes.append(c.state.on))
    c.toggle()
    c.toggle()
    assert changes == [True, False]


class BrokenLamp:
    def turn_on(self):
        raise OSError("sem rede")

    def set_white_percentage(self, **kwargs):
        return {"Error": "timeout"}


def test_erros_da_lampada_sao_logados_sem_derrubar_o_app(caplog):
    runner = Runner(BrokenLamp())
    c = LampController(runner)
    with caplog.at_level(logging.ERROR):
        c.toggle()
        runner.close()
    messages = [r.getMessage() for r in caplog.records]
    assert any("turn_on" in m for m in messages)
    assert any("timeout" in m for m in messages)
