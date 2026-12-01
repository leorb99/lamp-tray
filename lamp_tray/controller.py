"""Ações do usuário e sincronização: atualizam o estado e falam com a lâmpada. Sem Qt."""

import logging
from collections.abc import Callable

from .device import Runner
from .state import RGB, LampState, apply_dps, color_hsv, full_brightness

POLL_INTERVAL = 15  # segundos entre leituras com a lâmpada online
RETRY_MIN = 5  # espera após a primeira falha; dobra a cada falha seguinte
RETRY_MAX = 60

log = logging.getLogger(__name__)


class LampController:
    def __init__(
        self,
        runner: Runner,
        on_change: Callable[[], None] = lambda: None,
        state: LampState | None = None,
    ):
        self.runner = runner
        self.state = state or LampState()
        self.on_change = on_change
        # muda a cada ação local; leituras pedidas antes dela estão desatualizadas
        self._generation = 0
        self._failures = 0

    # --- ações do usuário ---

    def push(self) -> None:
        """Envia o estado atual (ligado, modo, cor/temperatura, brilho) para a lâmpada."""
        s = self.state
        self._generation += 1
        if s.on is not True:
            self.runner.submit("turn_on")
            s.on = True
        if s.mode == "color":
            self.runner.submit("set_hsv", *color_hsv(s))
        else:
            # numa cena, mexer no brilho volta para o branco
            s.mode = "white"
            self.runner.submit("set_white_percentage", brightness=s.level, colourtemp=s.temp)
        self.on_change()

    def toggle(self) -> None:
        if self.state.on is True:
            self._generation += 1
            self.state.on = False
            self.runner.submit("turn_off")
            self.on_change()
        else:
            self.push()

    def set_white(self, temp: int) -> None:
        self.state.mode = "white"
        self.state.temp = temp
        self.push()

    def set_color(self, rgb: RGB) -> None:
        self.state.mode = "color"
        self.state.rgb = full_brightness(rgb)
        self.push()

    def set_level(self, level: int) -> None:
        self.state.level = level
        self.push()

    # --- sincronização com a lâmpada ---

    def request_status(self, deliver: Callable[[int, object], None]) -> None:
        """Pede o status da lâmpada em segundo plano.

        `deliver(generation, resposta)` é chamado na thread do Runner. Quem usa Qt deve
        repassar para a thread da UI (por um signal) e lá chamar `apply_status`.
        """
        generation = self._generation

        def done(future):
            if not future.cancelled():
                deliver(generation, future.result())

        self.runner.query("status").add_done_callback(done)

    def apply_status(self, generation: int, response: object) -> None:
        """Aplica uma resposta de `request_status`. Chamar na thread da UI."""
        dps = response.get("dps") if isinstance(response, dict) else None
        if not isinstance(dps, dict) or "Error" in response:
            if self.state.online is not False:
                error = response.get("Error") if isinstance(response, dict) else response
                log.warning("lâmpada sem conexão (%s); tentando de novo em segundo plano", error)
            self.state.online = False
            self._failures += 1
        else:
            if self.state.online is False:
                log.info("lâmpada conectada de novo")
            self.state.online = True
            self._failures = 0
            # se o usuário mexeu depois do pedido, o estado local é mais novo que a resposta
            if generation == self._generation:
                apply_dps(self.state, dps)
        self.on_change()

    def next_poll_delay(self) -> float:
        """Segundos até a próxima leitura: intervalo fixo online, espera crescente offline."""
        if self._failures == 0:
            return POLL_INTERVAL
        return min(RETRY_MIN * 2 ** (self._failures - 1), RETRY_MAX)
