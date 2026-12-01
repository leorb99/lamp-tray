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
    # None = desconhecido (antes da primeira leitura da lâmpada)
    on: bool | None = None
    online: bool | None = None
    # "scene" = cena ou modo música, escolhidos pelo app do celular
    mode: Literal["white", "color", "scene"] = "white"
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


def apply_dps(state: LampState, dps: dict) -> None:
    """Atualiza o estado com os DPS lidos da lâmpada (só as chaves presentes).

    20 = ligada, 21 = modo, 22 = brilho do branco (10 a 1000), 23 = temperatura (0 a 1000),
    24 = cor em HSV hex `hhhhssssvvvv` (h 0 a 360, s e v 0 a 1000).
    """
    if "20" in dps:
        state.on = bool(dps["20"])
    mode = dps.get("21")
    if mode == "white":
        state.mode = "white"
        if "22" in dps:
            state.level = round(dps["22"] / 10)
        if "23" in dps:
            state.temp = round(dps["23"] / 10)
    elif mode == "colour":
        state.mode = "color"
        if "24" in dps:
            h, s, v = parse_hsv16(dps["24"])
            state.rgb = tuple(round(c * 255) for c in colorsys.hsv_to_rgb(h, s, 1))
            state.level = round(v * 100)
    elif mode in ("scene", "music"):
        state.mode = "scene"


def parse_hsv16(value: str) -> HSV:
    """Converte `hhhhssssvvvv` (formato da lâmpada) para h, s, v de 0 a 1."""
    return (int(value[0:4], 16) / 360, int(value[4:8], 16) / 1000, int(value[8:12], 16) / 1000)


def display_color(state: LampState) -> RGB:
    """Cor do ícone da bandeja."""
    if not state.on:
        return OFF_COLOR
    if state.mode == "color":
        return state.rgb
    if state.mode == "scene":
        return (255, 255, 255)
    t = state.temp / 100
    return tuple(round(w + (c - w) * t) for w, c in zip(WARM, COOL, strict=True))
