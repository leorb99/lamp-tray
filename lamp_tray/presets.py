"""Opções do menu (cores, brancos, brilhos) e a descrição do estado. Python puro, sem Qt."""

from .state import RGB, LampState

TITLE = "Lâmpada Positivo"

COLORS: dict[str, RGB] = {
    "Vermelho": (255, 0, 0),
    "Laranja": (255, 110, 0),
    "Amarelo": (255, 220, 0),
    "Verde": (0, 255, 0),
    "Ciano": (0, 220, 255),
    "Azul": (0, 60, 255),
    "Roxo": (150, 0, 255),
    "Rosa": (255, 60, 160),
}
WHITES: dict[str, int] = {"Branco quente": 0, "Branco neutro": 50, "Branco frio": 100}
LEVELS = (10, 25, 50, 75, 100)

# a lâmpada guarda a cor em HSV com matiz inteiro; a cor lida de volta pode diferir um pouco
COLOR_TOLERANCE = 4


def current_color(state: LampState) -> str | None:
    """Nome da cor do menu que corresponde ao estado, se houver."""
    if state.mode != "color":
        return None
    for name, rgb in COLORS.items():
        if all(abs(a - b) <= COLOR_TOLERANCE for a, b in zip(rgb, state.rgb, strict=True)):
            return name
    return None


def current_white(state: LampState) -> str | None:
    """Nome do branco do menu que corresponde ao estado, se houver."""
    if state.mode != "white":
        return None
    return next((name for name, temp in WHITES.items() if temp == state.temp), None)


def describe(state: LampState) -> str:
    """Texto da dica do ícone, por exemplo "Lâmpada Positivo: Azul · 50%"."""
    if state.online is False:
        return f"{TITLE} (sem conexão)"
    if state.on is None:
        return TITLE
    if not state.on:
        return f"{TITLE}: desligada"
    if state.mode == "scene":
        return f"{TITLE}: cena"
    if state.mode == "color":
        name = current_color(state) or "Cor personalizada"
    else:
        name = current_white(state) or f"Branco ({state.temp}% frio)"
    return f"{TITLE}: {name} · {state.level}%"
