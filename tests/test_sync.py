from concurrent.futures import Future

import pytest
from pytest import approx

from lamp_tray.controller import POLL_INTERVAL, RETRY_MAX, RETRY_MIN, LampController
from lamp_tray.device import FakeLamp, Runner
from lamp_tray.state import LampState, apply_dps, parse_hsv16

# resposta real da lâmpada, desligada em modo branco
REAL_DPS = {"20": False, "21": "white", "22": 1000, "23": 0, "24": "011003e8000a", "34": True}


def test_apply_dps_le_o_modo_branco():
    s = LampState()
    apply_dps(s, {"20": True, "21": "white", "22": 500, "23": 1000})
    assert (s.on, s.mode, s.level, s.temp) == (True, "white", 50, 100)


def test_apply_dps_le_o_modo_cor_com_brilho_no_v():
    s = LampState()
    apply_dps(s, {"20": True, "21": "colour", "24": "00f003e801f4"})  # h=240 s=1000 v=500
    assert (s.mode, s.rgb, s.level) == ("color", (0, 0, 255), 50)


def test_apply_dps_cena_vira_modo_scene():
    s = LampState()
    apply_dps(s, {"20": True, "21": "scene"})
    assert s.mode == "scene"


def test_apply_dps_ignora_chaves_ausentes():
    s = LampState(on=True, level=30)
    apply_dps(s, {"21": "white"})
    assert (s.on, s.level) == (True, 30)


def test_parse_hsv16():
    assert parse_hsv16("011003e8000a") == approx((272 / 360, 1.0, 0.01))


class SyncRunner:
    """Runner síncrono: executa o método na hora (para testar a sincronização sem threads)."""

    def __init__(self, device):
        self.device = device

    def submit(self, method, *args, **kwargs):
        f = Future()
        f.set_result(getattr(self.device, method)(*args, **kwargs))
        return f

    query = submit


def poll(c):
    c.request_status(c.apply_status)


def test_status_preenche_o_estado_e_marca_online():
    lamp = FakeLamp()
    lamp.dps = dict(REAL_DPS)
    c = LampController(SyncRunner(lamp))
    poll(c)
    assert (c.state.on, c.state.online, c.state.mode, c.state.level) == (False, True, "white", 100)
    assert c.next_poll_delay() == POLL_INTERVAL


def test_primeira_acao_depois_da_leitura_nao_reenvia_turn_on_desnecessario():
    lamp = FakeLamp()
    lamp.dps["20"] = True
    c = LampController(SyncRunner(lamp))
    poll(c)
    c.set_level(50)
    assert [name for name, *_ in lamp.calls] == ["status", "set_white_percentage"]


def test_resposta_antiga_nao_sobrescreve_acao_do_usuario():
    lamp = FakeLamp()
    c = LampController(SyncRunner(lamp))
    pending = []
    c.request_status(lambda gen, resp: pending.append((gen, resp)))  # lâmpada responde "branco"
    c.set_color((255, 0, 0))  # usuário muda antes da resposta chegar na UI
    c.apply_status(*pending[0])
    assert c.state.mode == "color"
    assert c.state.online is True


@pytest.mark.parametrize(
    "response",
    [None, {"Error": "Network Error: Device Unreachable", "Err": "905"}, {}],
)
def test_falha_marca_offline_e_espera_cada_vez_mais(response):
    c = LampController(SyncRunner(FakeLamp()))
    delays = []
    for _ in range(6):
        c.apply_status(0, response)
        delays.append(c.next_poll_delay())
    assert c.state.online is False
    assert delays == [RETRY_MIN, 10, 20, 40, RETRY_MAX, RETRY_MAX]


def test_volta_ao_intervalo_normal_quando_reconecta():
    c = LampController(SyncRunner(FakeLamp()))
    c.apply_status(0, None)
    poll(c)
    assert c.state.online is True
    assert c.next_poll_delay() == POLL_INTERVAL


def test_on_change_e_chamado_a_cada_leitura():
    changes = []
    c = LampController(SyncRunner(FakeLamp()), on_change=lambda: changes.append(1))
    poll(c)
    c.apply_status(0, None)
    assert len(changes) == 2


def test_request_status_pelo_runner_de_verdade_entrega_a_resposta():
    lamp = FakeLamp()
    runner = Runner(lamp)
    got = []
    LampController(runner).request_status(lambda gen, resp: got.append((gen, resp)))
    runner.close()
    assert got == [(0, {"dps": lamp.dps})]


def test_fake_lamp_reflete_os_comandos_no_status():
    lamp = FakeLamp()
    c = LampController(SyncRunner(lamp))
    c.set_color((0, 0, 255))
    c.set_level(50)
    c2 = LampController(SyncRunner(lamp))  # outro "app" lendo a mesma lâmpada
    poll(c2)
    assert (c2.state.on, c2.state.mode, c2.state.rgb, c2.state.level) == (
        True,
        "color",
        (0, 0, 255),
        50,
    )


def test_avisa_so_na_mudanca_de_online_para_offline_e_de_volta(caplog):
    c = LampController(SyncRunner(FakeLamp()))
    with caplog.at_level("INFO", logger="lamp_tray.controller"):
        for _ in range(3):
            c.apply_status(0, {"Error": "Network Error: Device Unreachable"})
        poll(c)
        poll(c)
    assert [r.levelname for r in caplog.records] == ["WARNING", "INFO"]
