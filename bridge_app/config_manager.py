"""
Manages the Bridge configuration stored in a local JSON file.

Config file location (in order of preference):
  1. $BRIDGE_CONFIG_PATH env var (for dev/testing)
  2. %APPDATA%/GermanAnkiHelperBridge/config.json  (Windows default)
  3. ~/.german_anki_bridge/config.json              (fallback)
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

APP_NAME = "GermanAnkiHelperBridge"

DEFAULTS: dict[str, Any] = {
    "backend_url": "",
    "bridge_token": "",
    "bridge_id": "recipient-bridge-local",
    "target_deck": "Deutsch::Aktiver_Wortschatz",
    "poll_interval_seconds": 30,
    "anki_connect_url": "http://localhost:8765",
}


def _config_path() -> Path:
    env_override = os.environ.get("BRIDGE_CONFIG_PATH")
    if env_override:
        return Path(env_override)
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA", Path.home())
        return Path(appdata) / APP_NAME / "config.json"
    return Path.home() / f".{APP_NAME.lower()}" / "config.json"


CONFIG_PATH: Path = _config_path()


def load_config() -> dict[str, Any]:
    """Return config dict merged with defaults. Missing keys fall back to defaults."""
    cfg = dict(DEFAULTS)
    if CONFIG_PATH.exists():
        try:
            with CONFIG_PATH.open("r", encoding="utf-8") as f:
                saved = json.load(f)
            cfg.update({k: v for k, v in saved.items() if k in DEFAULTS})
        except (json.JSONDecodeError, OSError):
            pass  # corrupted — return defaults
    return cfg


def save_config(cfg: dict[str, Any]) -> None:
    """Persist config to disk (creates directories as needed)."""
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with CONFIG_PATH.open("w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)


def is_first_run() -> bool:
    """True if no config file exists yet or backend_url is empty."""
    if not CONFIG_PATH.exists():
        return True
    cfg = load_config()
    return not cfg.get("backend_url") or not cfg.get("bridge_token")
