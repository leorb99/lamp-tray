# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

PyQt6 system-tray app (package `lamp_tray/`) that controls a Positivo RGB smart lamp (a Tuya device) over the local network via `tinytuya`. The UI strings, comments, log messages and commit messages are in Brazilian Portuguese. Keep them that way. `ROADMAP.md` has the development plan and the workflow (one branch + PR per item, merge only with green CI).

## Commands

```sh
python3 -m venv --system-site-packages .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/lamp-tray            # or: .venv/bin/python -m lamp_tray
.venv/bin/lamp-tray --fake     # no lamp/config needed: FakeLamp logs each command
.venv/bin/lamp-tray --debug    # verbose logs (every command sent)

.venv/bin/python -m pytest                         # tests (pytest may come from the system, so call it as a module)
.venv/bin/python -m pytest tests/test_controller.py -k cor   # a single test
.venv/bin/ruff check . && .venv/bin/ruff format .  # lint + format (CI runs both, plus pytest)
```

The venv uses the distro's PyQt6 (`python3-pyqt6` on Fedora) through `--system-site-packages`. Only that build loads KDE's platform theme (Breeze style, color scheme, icons). The pip wheel falls back to Fusion, which is what CI uses. `tests/test_overlay.py` and `tests/test_theme.py` run Qt with `QT_QPA_PLATFORM=offscreen`. To check the overlay on the real KDE desktop, run `lamp-tray --fake --debug` and call the tray item's D-Bus methods (`org.kde.StatusNotifierItem.Activate` / `SecondaryActivate`) on its unique bus name. SIGINT/SIGTERM quit cleanly. The tests use the `FakeLamp` + `Runner` fixtures from `tests/conftest.py`. `sent(controller)` waits for queued commands and returns the recorded calls.

The app needs `~/.config/lampada/config.json` (outside the repo, contains the device's `local_key` secret; `--config` overrides the path):

```json
{"dev_id": "...", "ip": "192.168.0.173", "local_key": "...", "version": 3.5}
```

`devices.json`, `tinytuya.json`, `tuya-raw.json` and `snapshot.json` are tinytuya wizard output with secrets. They are git-ignored; never commit them. On GNOME the tray icon needs the AppIndicator extension.

## Architecture

Only `tray.py`, `overlay.py`, `theme.py`, `kwin.py` and `__main__.py` import Qt. Everything else is plain Python and can be tested with `FakeLamp`.

- **`state.py`**: `LampState` dataclass (`on`, `online`, `mode` = `"white"`/`"color"`/`"scene"`, `temp` 0–100, `rgb`, `level` %) plus the color math. `rgb` is always stored at full brightness (`full_brightness`); `color_hsv` combines its hue and saturation with `level` as V for `set_hsv`, so colors stay saturated when dimmed. `apply_dps` reads the lamp's raw DPS (20 power, 21 mode, 22 white brightness 10–1000, 23 temp 0–1000, 24 colour `hhhhssssvvvv`) into the state. `display_color` gives the icon color.
- **`controller.py`**: `LampController` holds the state.
  - Each action (`toggle`, `set_white`, `set_color`, `set_level`) updates the state and calls `push()`, which sends the whole state (power plus color or white temperature plus brightness) and then calls `on_change` (the tray's `refresh`).
  - Sync: `request_status(deliver)` queues a `status` read, and `apply_status` applies the reply. Every local action bumps `_generation`, and a reply requested before the latest action only updates `online`, never the state, so it can't undo what the user just did. `next_poll_delay()` returns `POLL_INTERVAL` while online and an exponential backoff while offline.
- **`device.py`**:
  - `open_lamp()` builds the `tinytuya.BulbDevice`, with limited retries so an offline lamp fails in about 7 s instead of 35 s and doesn't block the queue.
  - `FakeLamp` accepts any method, records it in `.calls`, logs it, and keeps fake `dps` so `status()` reflects the commands it received.
  - `Runner` runs device methods on a single-worker thread, so commands and status reads stay in order and the UI never blocks. `submit()` logs errors as ERROR. `query()` logs them only as DEBUG, for polling. Don't touch Qt objects from inside `Runner` jobs.
- **`presets.py`**: the menu options (`COLORS`, `WHITES`, `LEVELS`), which of them match the state (`current_color` allows a small tolerance because colors read back from the lamp's HSV differ slightly), and `describe()` for the tooltip.
- **`autostart.py`**: the app always starts with the session; there's no option in the UI. On every launch except `--fake`, `main()` calls `ensure()`, which writes `$XDG_CONFIG_HOME/autostart/lamp-tray.desktop` (running `sys.executable -m lamp_tray`) when it is missing or its command is out of date, for example after the venv changed.
- **`tray.py`**: `Tray` (a `QSystemTrayIcon`).
  - Left click opens or closes the `Overlay`. Middle click (or a three-finger tap) toggles the power. Right click shows the menu (on/off, whites, colors, quit; brightness lives only in the overlay).
  - `refresh()` redraws the icon (a gray outline when offline), sets the tooltip, syncs the menu checkmarks and the "Ligar"/"Desligar" text, and calls `overlay.sync()`. Clicking a checkable action toggles its checkmark on its own; the action's `on_change` → `refresh()` then corrects it.
  - After the overlay closes, `Tray` keeps a reference to it until Qt destroys it (`_closing`). Dropping the last Python reference inside `closeEvent` destroys the C++ object mid-event and segfaults.
- **`overlay.py`**: `Overlay`, a frameless window with power, a brightness slider (with the theme's `brightness-high` icon, like the volume pop-up), white buttons, color swatches and quit.
  - The mouse wheel anywhere in it (including over the slider, via an event filter) changes brightness in 5% steps. Touchpad deltas are accumulated.
  - Brightness changes are debounced (200 ms) before `set_level`. `sync()` doesn't move the slider while the user is dragging or scrolling.
  - It closes on focus loss (deferred with `QTimer.singleShot(0, ...)`) or Esc, except while the color dialog is open.
- **`theme.py`**: `dialog_frame(palette)` loads the current Plasma theme's dialog background (`translucent/dialogs/background.svgz`, falling back to `dialogs/` and then to the `default` theme; the theme name comes from `plasmarc`). It recolors the SVG's `ColorScheme-*` classes from the palette and returns a `DialogFrame` that paints it as 9 slices. The overlay sets `WA_TranslucentBackground` and paints it, so it looks like the native tray pop-ups. Outside Plasma it returns `None` and the overlay keeps the style's opaque background.
- **`kwin.py` + `kwin_place.js`**: on Wayland a window can't position itself, so on KDE the app loads a KWin script over D-Bus at startup and unloads it on quit. For windows whose app_id is `lamp-tray` (set by `app.setDesktopFileName`), the script places them like tray pop-ups: against the panel the cursor is on (the cursor is outside the work area), aligned with the cursor and clamped to the work area. If the cursor isn't on a panel, it centers them on it. It also makes them active, kept above and borderless. Elsewhere the compositor places the window. A single-shot `QTimer` drives the polling. Status replies arrive on the Runner thread and are relayed to the UI thread through a `pyqtSignal` (`_StatusBridge`) before `apply_status` runs.
- **`__main__.py`**: `main()` parses arguments, sets up logging and wires everything together. Nothing runs at import time.

`state.on` and `state.online` start as `None` (unknown) until the first status reply. Tests for the sync logic use a synchronous `SyncRunner` (in `tests/test_sync.py`) instead of threads.
