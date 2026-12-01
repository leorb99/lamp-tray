"""Estado local da lâmpada e as contas de cor. Python puro, sem Qt."""

from dataclasses import dataclass
from typing import Literal

RGB = tuple[int, int, int]

OFF_COLOR: RGB = (120, 120, 120)
WARM: RGB = (255, 180, 107)
COOL: RGB = (200, 220, 255)


@dataclass
class LampState:
    # None = desconhecido (a lâmpada ainda não é consultada)
    on: bool | None = None
    mode: Literal["white", "color"] = "white"
    temp: int = 0  # 0 = quente, 100 = frio
    rgb: RGB = (255, 255, 255)
    level: int = 100  # brilho em %


def scaled_rgb(state: LampState) -> RGB:
    """Cor enviada no modo cor: o RGB escalado pelo brilho."""
    return tuple(round(c * state.level / 100) for c in state.rgb)


def display_color(state: LampState) -> RGB:
    """Cor do ícone da bandeja."""
    if not state.on:
        return OFF_COLOR
    if state.mode == "color":
        return state.rgb
    t = state.temp / 100
    return tuple(round(w + (c - w) * t) for w, c in zip(WARM, COOL, strict=True))
