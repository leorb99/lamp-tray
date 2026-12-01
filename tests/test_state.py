from lamp_tray.state import COOL, OFF_COLOR, WARM, LampState, display_color, scaled_rgb


def test_scaled_rgb_aplica_o_brilho():
    assert scaled_rgb(LampState(rgb=(0, 60, 255), level=50)) == (0, 30, 128)
    assert scaled_rgb(LampState(rgb=(10, 20, 30), level=100)) == (10, 20, 30)


def test_icone_cinza_quando_desligada_ou_desconhecida():
    assert display_color(LampState(on=False, mode="color", rgb=(255, 0, 0))) == OFF_COLOR
    assert display_color(LampState(on=None)) == OFF_COLOR


def test_icone_mostra_a_cor_no_modo_cor():
    assert display_color(LampState(on=True, mode="color", rgb=(255, 0, 0))) == (255, 0, 0)


def test_icone_interpola_a_temperatura_do_branco():
    assert display_color(LampState(on=True, temp=0)) == WARM
    assert display_color(LampState(on=True, temp=100)) == COOL
    assert display_color(LampState(on=True, temp=50)) == (228, 200, 181)
