"""
settings.py – Load and save application configuration from config.json.
"""

import json
import os
import sys

# When running as a PyInstaller frozen exe, __file__ points to the temp extraction
# directory which is deleted on exit. Use the exe's own directory instead.
if getattr(sys, "frozen", False):
    _base_dir = os.path.dirname(sys.executable)
else:
    _base_dir = os.path.dirname(__file__)

CONFIG_FILE = os.path.join(_base_dir, "config.json")

DEFAULTS = {
    "modbus_ip": "10.10.10.10",
    "modbus_port": 502,
    "coil_address": 3,
    "poll_ms": 150,
    "alarm_text": "!!! Alarm !!!",
}


def load() -> dict:
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        # Fill in any missing keys with defaults
        for key, value in DEFAULTS.items():
            data.setdefault(key, value)
        return data
    except Exception:
        return dict(DEFAULTS)


def save(config: dict) -> None:
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=4)
