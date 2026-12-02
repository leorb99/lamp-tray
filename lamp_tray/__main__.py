"""Ponto de entrada: `python -m lamp_tray` ou `lamp-tray`."""

import argparse
import logging
import signal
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
        format=("%(relativeCreated)7d " if args.debug else "")
        + "%(levelname)s %(name)s: %(message)s",
    )

    if args.fake:
        device = FakeLamp()
    else:
        try:
            device = open_lamp(load_config(args.config))
        except ConfigError as exc:
            log.error("%s (use --fake para rodar sem a lâmpada)", exc)
            return 1

    from PyQt6.QtCore import QTimer
    from PyQt6.QtWidgets import QApplication, QSystemTrayIcon

    from . import kwin
    from .tray import Tray

    app = QApplication(sys.argv[:1])
    app.setQuitOnLastWindowClosed(False)
    # vira o app_id no Wayland; o script do KWin reconhece a janelinha por ele
    app.setDesktopFileName("lamp-tray")

    # Ctrl+C / kill fecham direito (e descarregam o script do KWin). O timer devolve o
    # controle ao Python de tempos em tempos para os handlers de sinal rodarem.
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: app.quit())
    signal_timer = QTimer(interval=300)
    signal_timer.timeout.connect(lambda: None)
    signal_timer.start()

    if kwin.load_place_script():
        app.aboutToQuit.connect(kwin.unload_place_script)
    if not QSystemTrayIcon.isSystemTrayAvailable():
        log.warning(
            "bandeja do sistema indisponível. No GNOME, instale e ative a extensão AppIndicator."
        )

    if not args.fake:  # testes com --fake não mexem no início automático
        from . import autostart

        try:
            if autostart.ensure():
                log.info("vai abrir junto com a sessão (%s)", autostart.desktop_file())
        except OSError:
            log.exception("não foi possível configurar o início automático")

    runner = Runner(device)
    tray = Tray(LampController(runner), on_quit=app.quit)
    tray.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
