from pytest import approx

from lamp_tray.state import (
    COOL,
    OFF_COLOR,
    WARM,
    LampState,
    color_hsv,
    display_color,
    full_brightness,
)


def test_color_hsv_usa_o_level_como_brilho():
    h, s, v = color_hsv(LampState(rgb=(255, 0, 0), level=50))
    assert (h, s, v) == approx((0, 1, 0.5))


def test_color_hsv_mantem_a_saturacao_em_qualquer_brilho():
    _, s_cheio, _ = color_hsv(LampState(rgb=(0, 60, 255), level=100))
    _, s_baixo, _ = color_hsv(LampState(rgb=(0, 60, 255), level=10))
    assert s_baixo == s_cheio == approx(1)


def test_full_brightness_leva_a_cor_ao_brilho_maximo():
    assert full_brightness((128, 0, 0)) == (255, 0, 0)
    assert full_brightness((0, 30, 128)) == (0, 60, 255)
    assert full_brightness((0, 0, 0)) == (255, 255, 255)


def test_icone_cinza_quando_desligada_ou_desconhecida():
    assert display_color(LampState(on=False, mode="color", rgb=(255, 0, 0))) == OFF_COLOR
    assert display_color(LampState(on=None)) == OFF_COLOR


def test_icone_mostra_a_cor_no_modo_cor():
    assert display_color(LampState(on=True, mode="color", rgb=(255, 0, 0))) == (255, 0, 0)


def test_icone_interpola_a_temperatura_do_branco():
    assert display_color(LampState(on=True, temp=0)) == WARM
    assert display_color(LampState(on=True, temp=100)) == COOL
    assert display_color(LampState(on=True, temp=50)) == (228, 200, 181)
