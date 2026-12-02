import sys

import pytest

from lamp_tray import autostart


@pytest.fixture(autouse=True)
def config_home(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    return tmp_path


def test_ativar_cria_o_desktop_com_o_python_atual(config_home):
    assert not autostart.is_enabled()
    autostart.enable()
    path = config_home / "autostart" / "lamp-tray.desktop"
    assert autostart.is_enabled()
    content = path.read_text()
    assert content.startswith("[Desktop Entry]\n")
    assert f"Exec={autostart.quote_exec_arg(sys.executable)} -m lamp_tray\n" in content


def test_desativar_remove_e_nao_falha_se_ja_nao_existe():
    autostart.set_enabled(True)
    autostart.set_enabled(False)
    assert not autostart.is_enabled()
    autostart.disable()


@pytest.mark.parametrize(
    ("arg", "quoted"),
    [
        ("/home/leo/.venv/bin/python", "/home/leo/.venv/bin/python"),
        ("/home/meu usuário/py", '"/home/meu usuário/py"'),
        ('/a/"b"', '"/a/\\"b\\""'),
        ("/a/$x", '"/a/\\$x"'),
    ],
)
def test_aspas_no_exec(arg, quoted):
    assert autostart.quote_exec_arg(arg) == quoted


def test_porcento_e_escapado_no_exec():
    assert "Exec=/a/100%%/python -m lamp_tray\n" in autostart.desktop_entry(
        ["/a/100%/python", "-m", "lamp_tray"]
    )
