# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

PyQt6 system-tray app (package `lamp_tray/`) that controls a Positivo RGB smart lamp (a Tuya device) over the local network via `tinytuya`. The UI strings, comments, log messages and commit messages are in Brazilian Portuguese. Keep them that way. `ROADMAP.md` has the development plan and the workflow (one branch + PR per item, merge only with green CI).

## Commands

```sh
python -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/lamp-tray            # or: .venv/bin/python -m lamp_tray
.venv/bin/lamp-tray --fake     # no lamp/config needed: FakeLamp logs each command
.venv/bin/lamp-tray --debug    # verbose logs (every command sent)

.venv/bin/pytest                                   # tests (no Qt, no lamp)
.venv/bin/pytest tests/test_controller.py -k cor   # a single test
.venv/bin/ruff check . && .venv/bin/ruff format .  # lint + format (CI runs both, plus pytest)
```

The tests use the `FakeLamp` + `Runner` fixtures from `tests/conftest.py`. `sent(controller)` waits for queued commands and returns the recorded calls.

The app needs `~/.config/lampada/config.json` (outside the repo, contains the device's `local_key` secret; `--config` overrides the path):

```json
{"dev_id": "...", "ip": "192.168.0.173", "local_key": "...", "version": 3.5}
```

`devices.json`, `tinytuya.json`, `tuya-raw.json` and `snapshot.json` are tinytuya wizard output with secrets. They are git-ignored; never commit them. On GNOME the tray icon needs the AppIndicator extension.

## Architecture

Only `tray.py` and `__main__.py` import Qt. Everything else is plain Python and can be tested with `FakeLamp`.

- **`state.py`**: `LampState` dataclass (`on`, `mode` = `"white"`/`"color"`, `temp` 0–100, `rgb`, `level` %) plus the color math. `rgb` is always stored at full brightness (`full_brightness`); `color_hsv` combines its hue and saturation with `level` as V for `set_hsv`, so colors stay saturated when dimmed. `display_color` gives the icon color.
- **`controller.py`**: `LampController` holds the state. Each action (`toggle`, `set_white`, `set_color`, `set_level`) updates it and calls `push()`, which sends the whole state (power plus color or white temperature plus brightness) and then calls `on_change` (the tray's `refresh`).
- **`device.py`**: `open_lamp()` builds the `tinytuya.BulbDevice`. `FakeLamp` accepts any method, records it in `.calls` and logs it. `Runner.submit(method, ...)` runs device methods on a single-worker thread, so commands stay in order and the UI never blocks. Errors are only logged. Don't touch Qt objects from inside `Runner` jobs.
- **`tray.py`**: `Tray` (a `QSystemTrayIcon`) builds the menu and redraws the icon. A left click toggles the power.
- **`__main__.py`**: `main()` parses arguments, sets up logging and wires everything together. Nothing runs at import time.

The state is local and never read back from the device yet (Roadmap Phase 1). `state.on` starts as `None`, so the first action always sends `turn_on`.
