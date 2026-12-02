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

- **`state.py`**: `LampState` dataclass (`on`, `online`, `mode` = `"white"`/`"color"`/`"scene"`, `temp` 0–100, `rgb`, `level` %) plus the color math. `rgb` is always stored at full brightness (`full_brightness`); `color_hsv` combines its hue and saturation with `level` as V for `set_hsv`, so colors stay saturated when dimmed. `apply_dps` reads the lamp's raw DPS (20 power, 21 mode, 22 white brightness 10–1000, 23 temp 0–1000, 24 colour `hhhhssssvvvv`) into the state. `display_color` gives the icon color.
- **`controller.py`**: `LampController` holds the state.
  - Each action (`toggle`, `set_white`, `set_color`, `set_level`) updates the state and calls `push()`, which sends the whole state (power plus color or white temperature plus brightness) and then calls `on_change` (the tray's `refresh`).
  - Sync: `request_status(deliver)` queues a `status` read, and `apply_status` applies the reply. Every local action bumps `_generation`, and a reply requested before the latest action only updates `online`, never the state, so it can't undo what the user just did. `next_poll_delay()` returns `POLL_INTERVAL` while online and an exponential backoff while offline.
- **`device.py`**:
  - `open_lamp()` builds the `tinytuya.BulbDevice`, with limited retries so an offline lamp fails in about 7 s instead of 35 s and doesn't block the queue.
  - `FakeLamp` accepts any method, records it in `.calls`, logs it, and keeps fake `dps` so `status()` reflects the commands it received.
  - `Runner` runs device methods on a single-worker thread, so commands and status reads stay in order and the UI never blocks. `submit()` logs errors as ERROR. `query()` logs them only as DEBUG, for polling. Don't touch Qt objects from inside `Runner` jobs.
- **`presets.py`**: the menu options (`COLORS`, `WHITES`, `LEVELS`), which of them match the state (`current_color` allows a small tolerance because colors read back from the lamp's HSV differ slightly), and `describe()` for the tooltip.
- **`autostart.py`**: turns starting with the session on or off by writing or removing `$XDG_CONFIG_HOME/autostart/lamp-tray.desktop`, which runs `sys.executable -m lamp_tray`.
- **`tray.py`**: `Tray` (a `QSystemTrayIcon`) builds the menu. In `refresh()` it redraws the icon (a gray outline when offline), sets the tooltip, and syncs the checkmarks and the "Ligar"/"Desligar" text with the state. Clicking a checkable action toggles its checkmark on its own; the action's `on_change` → `refresh()` then corrects it. A left click on the icon toggles the power. A single-shot `QTimer` drives the polling. Status replies arrive on the Runner thread and are relayed to the UI thread through a `pyqtSignal` (`_StatusBridge`) before `apply_status` runs.
- **`__main__.py`**: `main()` parses arguments, sets up logging and wires everything together. Nothing runs at import time.

`state.on` and `state.online` start as `None` (unknown) until the first status reply. Tests for the sync logic use a synchronous `SyncRunner` (in `tests/test_sync.py`) instead of threads.
