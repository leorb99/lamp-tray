import pytest

from lamp_tray.controller import LampController
from lamp_tray.device import FakeLamp, Runner


@pytest.fixture
def fake():
    return FakeLamp()


@pytest.fixture
def runner(fake):
    r = Runner(fake)
    yield r
    r.close()


@pytest.fixture
def controller(runner):
    return LampController(runner)


def sent(controller):
    """Espera os comandos pendentes e devolve [(método, args, kwargs), ...]."""
    controller.runner.close()
    return controller.runner.device.calls
