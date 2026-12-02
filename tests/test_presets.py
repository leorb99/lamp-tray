from lamp_tray.presets import COLORS, current_color, current_white, describe
from lamp_tray.state import LampState, apply_dps, color_hsv


def test_cores_do_menu_ja_estao_no_brilho_maximo():
    # o controlador guarda a cor no brilho máximo; os presets precisam bater com isso
    assert all(max(rgb) == 255 for rgb in COLORS.values())


def test_cor_reconhecida_depois_de_ida_e_volta_pela_lampada():
    for name, rgb in COLORS.items():
        h, s, v = color_hsv(LampState(rgb=rgb))
        hexvalue = f"{round(h * 360):04x}{round(s * 1000):04x}{round(v * 1000):04x}"
        state = LampState(on=True)
        apply_dps(state, {"21": "colour", "24": hexvalue})
        assert current_color(state) == name


def test_cor_personalizada_nao_marca_nenhuma():
    assert current_color(LampState(mode="color", rgb=(200, 255, 0))) is None


def test_branco():
    assert current_white(LampState(mode="white", temp=50)) == "Branco neutro"
    assert current_white(LampState(mode="white", temp=37)) is None
    assert current_white(LampState(mode="color", temp=50)) is None


def test_describe():
    assert describe(LampState()) == "Lâmpada Positivo"
    assert describe(LampState(online=False, on=True)) == "Lâmpada Positivo (sem conexão)"
    assert describe(LampState(on=False)) == "Lâmpada Positivo: desligada"
    assert describe(LampState(on=True, mode="scene")) == "Lâmpada Positivo: cena"
    assert (
        describe(LampState(on=True, mode="color", rgb=(0, 60, 255), level=50))
        == "Lâmpada Positivo: Azul · 50%"
    )
    assert (
        describe(LampState(on=True, mode="color", rgb=(200, 255, 0), level=10))
        == "Lâmpada Positivo: Cor personalizada · 10%"
    )
    assert describe(LampState(on=True, temp=100)) == "Lâmpada Positivo: Branco frio · 100%"
    assert (
        describe(LampState(on=True, temp=37, level=1)) == "Lâmpada Positivo: Branco (37% frio) · 1%"
    )
