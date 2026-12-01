"""Ponto de entrada: `python -m lamp_tray` ou `lamp-tray`."""

import argparse
import logging
import sys
from pathlib import Path

from .config import DEFAULT_PATH, ConfigError, load_config
from .controller import LampController
from .device import FakeLamp, Runner, open_lamp

log = logging.getLogger("lamp_tray")


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="lamp-tray", description=__doc__)
    parser.add_argument("--fake", action="store_true", help="roda sem a lâmpada (só loga)")
    parser.add_argument("--config", type=Path, default=DEFAULT_PATH, help="arquivo de config")
    parser.add_argument("--debug", action="store_true", help="logs detalhados")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.INFO,
        format="%(levelname)s %(name)s: %(message)s",
    )

    if args.fake:
        device = FakeLamp()
    else:
        try:
            device = open_lamp(load_config(args.config))
        except ConfigError as exc:
            log.error("%s (use --fake para rodar sem a lâmpada)", exc)
            return 1

    from PyQt6.QtWidgets import QApplication, QSystemTrayIcon

    from .tray import Tray

    app = QApplication(sys.argv[:1])
    app.setQuitOnLastWindowClosed(False)
    if not QSystemTrayIcon.isSystemTrayAvailable():
        log.warning(
            "bandeja do sistema indisponível. No GNOME, instale e ative a extensão AppIndicator."
        )

    runner = Runner(device)
    tray = Tray(LampController(runner), on_quit=app.quit)
    tray.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
