"""
settings.py – Load and save application configuration from config.json.
"""

import json
import os

CONFIG_FILE = os.path.join(os.path.dirname(__file__), "config.json")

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
