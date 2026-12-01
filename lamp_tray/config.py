"""Leitura do config da lâmpada (~/.config/lampada/config.json)."""

import json
from dataclasses import dataclass
from pathlib import Path

DEFAULT_PATH = Path.home() / ".config" / "lampada" / "config.json"


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    dev_id: str
    ip: str
    local_key: str
    version: float = 3.3


def load_config(path: Path = DEFAULT_PATH) -> Config:
    try:
        data = json.loads(path.read_text())
    except FileNotFoundError:
        raise ConfigError(f"Config não encontrada: {path}") from None
    except json.JSONDecodeError as exc:
        raise ConfigError(f"Config inválida em {path}: {exc}") from None

    missing = [k for k in ("dev_id", "ip", "local_key") if k not in data]
    if missing:
        raise ConfigError(f"Faltam campos em {path}: {', '.join(missing)}")

    return Config(
        dev_id=data["dev_id"],
        ip=data["ip"],
        local_key=data["local_key"],
        version=float(data.get("version", 3.3)),
    )
