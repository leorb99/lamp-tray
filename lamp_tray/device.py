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
    return lamp


class FakeLamp:
    """Lâmpada de mentira para desenvolver sem o dispositivo: registra e loga as chamadas."""

    def __init__(self):
        self.calls: list[tuple[str, tuple, dict]] = []

    def __getattr__(self, name):
        if name.startswith("_"):
            raise AttributeError(name)

        def call(*args, **kwargs):
            self.calls.append((name, args, kwargs))
            params = ", ".join([*map(repr, args), *(f"{k}={v!r}" for k, v in kwargs.items())])
            log.info("[fake] %s(%s)", name, params)
            return {}

        return call


class Runner:
    """Executa os métodos da lâmpada numa única thread: serializa os comandos e não trava a UI.

    Erros só são logados. Os jobs nunca devem mexer em objetos do Qt.
    """

    def __init__(self, device):
        self.device = device
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="lamp")

    def submit(self, method: str, *args, **kwargs) -> Future:
        fn = getattr(self.device, method)

        def job():
            log.debug("enviando %s %s %s", method, args, kwargs)
            try:
                res = fn(*args, **kwargs)
            except Exception:
                log.exception("erro ao falar com a lâmpada (%s)", method)
                return None
            if isinstance(res, dict) and "Error" in res:
                log.error("erro da lâmpada (%s): %s", method, res["Error"])
            return res

        return self._executor.submit(job)

    def close(self, wait: bool = True) -> None:
        self._executor.shutdown(wait=wait)
