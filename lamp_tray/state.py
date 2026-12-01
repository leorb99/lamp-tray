"""Estado local da lâmpada e as contas de cor. Python puro, sem Qt."""

import colorsys
from dataclasses import dataclass
from typing import Literal

RGB = tuple[int, int, int]
HSV = tuple[float, float, float]

OFF_COLOR: RGB = (120, 120, 120)
WARM: RGB = (255, 180, 107)
COOL: RGB = (200, 220, 255)


@dataclass
class LampState:
    # None = desconhecido (a lâmpada ainda não é consultada)
    on: bool | None = None
    mode: Literal["white", "color"] = "white"
    temp: int = 0  # 0 = quente, 100 = frio
    rgb: RGB = (255, 255, 255)  # sempre no brilho máximo; o brilho fica em `level`
    level: int = 100  # brilho em %


def full_brightness(rgb: RGB) -> RGB:
    """A mesma cor (matiz e saturação) no brilho máximo."""
    h, s, _ = colorsys.rgb_to_hsv(*(c / 255 for c in rgb))
    return tuple(round(c * 255) for c in colorsys.hsv_to_rgb(h, s, 1))


def color_hsv(state: LampState) -> HSV:
    """Cor enviada no modo cor: matiz e saturação do RGB, brilho (V) do `level`. Tudo de 0 a 1."""
    h, s, _ = colorsys.rgb_to_hsv(*(c / 255 for c in state.rgb))
    return (h, s, state.level / 100)


def display_color(state: LampState) -> RGB:
    """Cor do ícone da bandeja."""
    if not state.on:
        return OFF_COLOR
    if state.mode == "color":
        return state.rgb
    t = state.temp / 100
    return tuple(round(w + (c - w) * t) for w, c in zip(WARM, COOL, strict=True))
