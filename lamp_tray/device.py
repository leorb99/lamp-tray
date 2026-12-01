"""Acesso à lâmpada: o dispositivo real (tinytuya), o falso e o executor em segundo plano."""

import logging
from concurrent.futures import Future, ThreadPoolExecutor

from .config import Config

log = logging.getLogger(__name__)


def open_lamp(config: Config):
    import tinytuya

    lamp = tinytuya.BulbDevice(
        dev_id=config.dev_id,
        address=config.ip,
        local_key=config.local_key,
        version=config.version,
    )
    lamp.set_socketTimeout(3)
    # o padrão (5 tentativas, 5 s entre elas) leva ~35 s para desistir de uma lâmpada offline
    # e trava a fila de comandos; assim leva ~7 s
    lamp.set_socketRetryLimit(2)
    lamp.set_socketRetryDelay(1)
    return lamp


class FakeLamp:
    """Lâmpada de mentira para desenvolver sem o dispositivo.

    Registra e loga as chamadas em `calls` e guarda os DPS, para que `status()` responda
    como a lâmpada real (só para os métodos que o app usa).
    """

    def __init__(self):
        self.calls: list[tuple[str, tuple, dict]] = []
        self.dps = {"20": False, "21": "white", "22": 1000, "23": 0, "24": "000003e803e8"}

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)
        effect = getattr(self, f"_fake_{name}", None)

        def call(*args, **kwargs):
            self.calls.append((name, args, kwargs))
            params = ", ".join([*map(repr, args), *(f"{k}={v!r}" for k, v in kwargs.items())])
            log.info("[fake] %s(%s)", name, params)
            return effect(*args, **kwargs) if effect else {}

        return call

    def _fake_status(self):
        return {"dps": dict(self.dps)}

    def _fake_turn_on(self):
        self.dps["20"] = True
        return {}

    def _fake_turn_off(self):
        self.dps["20"] = False
        return {}

    def _fake_set_white_percentage(self, brightness=100, colourtemp=0):
        self.dps.update({"20": True, "21": "white", "22": max(10, brightness * 10)})
        self.dps["23"] = colourtemp * 10
        return {}

    def _fake_set_hsv(self, h, s, v):
        hexvalue = f"{round(h * 360):04x}{round(s * 1000):04x}{round(v * 1000):04x}"
        self.dps.update({"20": True, "21": "colour", "24": hexvalue})
        return {}


class Runner:
    """Executa os métodos da lâmpada numa única thread: serializa os comandos e não trava a UI.

    Erros só são logados. Os jobs nunca devem mexer em objetos do Qt.
    """

    def __init__(self, device):
        self.device = device
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="lamp")

    def submit(self, method: str, *args, **kwargs) -> Future:
        """Envia um comando. Erros são logados como ERROR."""
        return self._submit(logging.ERROR, method, args, kwargs)

    def query(self, method: str, *args, **kwargs) -> Future:
        """Como `submit`, mas erros só em DEBUG: para leituras periódicas, que tratam a falha."""
        return self._submit(logging.DEBUG, method, args, kwargs)

    def _submit(self, error_level: int, method: str, args: tuple, kwargs: dict) -> Future:
        fn = getattr(self.device, method)

        def job():
            log.debug("enviando %s %s %s", method, args, kwargs)
            try:
                res = fn(*args, **kwargs)
            except Exception:
                log.log(error_level, "erro ao falar com a lâmpada (%s)", method, exc_info=True)
                return None
            if isinstance(res, dict) and "Error" in res:
                log.log(error_level, "erro da lâmpada (%s): %s", method, res["Error"])
            return res

        return self._executor.submit(job)

    def close(self, wait: bool = True) -> None:
        self._executor.shutdown(wait=wait)
