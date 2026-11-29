# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

Single-file PyQt6 system-tray app (`lamp.py`) that controls a Positivo RGB smart lamp (a Tuya device) over the local network via `tinytuya`. The UI strings and comments are in Brazilian Portuguese. Keep them that way.

## Running

```sh
python -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python lamp.py
.venv/bin/python lamp.py --fake   # no lamp/config needed: FakeLamp logs each command to stderr
```

The app needs `~/.config/lampada/config.json` (git-ignored, contains the device's `local_key` secret):

```json
{"dev_id": "...", "ip": "192.168.0.50", "local_key": "...", "version": 3.3}
```

There are no tests, linter config, or build step. On GNOME the tray icon needs the AppIndicator extension.

## Architecture

- **Module-level script, not importable.** Loading the config, connecting to the lamp, building the `QApplication` and starting the event loop all run at import time. Importing `lamp.py` (for example from a test) starts the app and exits if the config is missing.
- **Local state, never read back from the device.** The global `state` dict (`on`, `mode` = `"white"`/`"color"`, `temp`, `rgb`, `level`) is the source of truth. If the lamp is changed from the phone app, the tray icon goes out of sync. `state["on"]` starts as `None` (unknown), so the first action always sends `turn_on`.
- **Command flow:** each menu action updates `state` and calls `push()`. `push()` sends the whole current state (power plus color or white temperature plus brightness) and then calls `refresh()` to redraw the icon.
- **Brightness in color mode** is done by scaling the RGB values by `level/100` before `set_colour`. White mode uses `set_white_percentage(brightness, colourtemp)`.
- **Threading:** every `tinytuya` call goes through `run()`, which submits it to a single-worker `ThreadPoolExecutor`. This keeps commands in order and keeps the UI thread free. Errors (exceptions or `{"Error": ...}` dicts) are only printed to stderr. Don't touch Qt objects from inside `run()` jobs.
- **Icon:** `make_icon()` draws a filled circle in `current_color()`. That is gray when off, the RGB value in color mode, or an interpolation from warm to cool for white temperatures.
- A left click on the tray icon (`ActivationReason.Trigger`) toggles the power.
