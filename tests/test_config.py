import json

import pytest

from lamp_tray.config import Config, ConfigError, load_config


def write(tmp_path, data):
    path = tmp_path / "config.json"
    path.write_text(data if isinstance(data, str) else json.dumps(data))
    return path


def test_carrega_config_valida(tmp_path):
    path = write(tmp_path, {"dev_id": "abc", "ip": "10.0.0.2", "local_key": "k", "version": "3.5"})
    assert load_config(path) == Config("abc", "10.0.0.2", "k", 3.5)


def test_versao_padrao_e_3_3(tmp_path):
    path = write(tmp_path, {"dev_id": "abc", "ip": "10.0.0.2", "local_key": "k"})
    assert load_config(path).version == 3.3


@pytest.mark.parametrize(
    ("content", "message"),
    [
        (None, "não encontrada"),
        ("{nao e json", "inválida"),
        ({"dev_id": "abc"}, "ip, local_key"),
    ],
)
def test_erros_de_config(tmp_path, content, message):
    path = tmp_path / "config.json" if content is None else write(tmp_path, content)
    with pytest.raises(ConfigError, match=message):
        load_config(path)
