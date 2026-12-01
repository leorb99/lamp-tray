"""Ações do usuário: atualizam o estado e enviam os comandos para a lâmpada. Sem Qt."""

from collections.abc import Callable

from .device import Runner
from .state import RGB, LampState, color_hsv, full_brightness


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

    def push(self) -> None:
        """Envia o estado atual (ligado, modo, cor/temperatura, brilho) para a lâmpada."""
        s = self.state
        if s.on is not True:
            self.runner.submit("turn_on")
            s.on = True
        if s.mode == "white":
            self.runner.submit("set_white_percentage", brightness=s.level, colourtemp=s.temp)
        else:
            self.runner.submit("set_hsv", *color_hsv(s))
        self.on_change()

    def toggle(self) -> None:
        if self.state.on is True:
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
