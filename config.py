import json
import os

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")

DEFAULTS = {
    "setup_complete": False,
    "dexcom": {
        "username": "",
        "password": "",
        "server": "US",
    },
    "thresholds": {
        "urgent_low": 75,
        "warning_low": 90,
        "warning_high": 160,
    },
    "colors": {
        "urgent_low": "#FF0000",
        "warning_low": "#FFFF00",
        "normal": "#00CC44",
        "warning_high": "#AA00FF",
    },
}


def _deep_merge(base: dict, override: dict) -> dict:
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def load() -> dict:
    if not os.path.exists(CONFIG_PATH):
        return _deep_merge({}, DEFAULTS)
    with open(CONFIG_PATH, "r") as f:
        saved = json.load(f)
    return _deep_merge(DEFAULTS, saved)


def save(cfg: dict) -> None:
    with open(CONFIG_PATH, "w") as f:
        json.dump(cfg, f, indent=2)


def get_version() -> str:
    version_file = os.path.join(os.path.dirname(__file__), "VERSION")
    try:
        with open(version_file, "r") as f:
            return f.read().strip()
    except FileNotFoundError:
        return "unknown"


def glucose_color(value: int, cfg: dict) -> str:
    t = cfg["thresholds"]
    c = cfg["colors"]
    if value < t["urgent_low"]:
        return c["urgent_low"]
    if value < t["warning_low"]:
        return c["warning_low"]
    if value <= t["warning_high"]:
        return c["normal"]
    return c["warning_high"]
