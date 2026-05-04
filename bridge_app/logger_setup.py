"""
logger_setup.py — Configure file + stream logging for the Bridge.

Log file location: same directory as config (APPDATA/GermanAnkiHelperBridge/bridge.log).
Rolls over at 1 MB, keeps 3 backups.
"""
from __future__ import annotations

import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

from bridge_app.config_manager import CONFIG_PATH

LOG_PATH: Path = CONFIG_PATH.parent / "bridge.log"

_CONFIGURED = False


def setup_logging(level: int = logging.INFO) -> None:
    global _CONFIGURED
    if _CONFIGURED:
        return
    _CONFIGURED = True

    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)

    fmt = logging.Formatter(
        "%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    root = logging.getLogger()
    root.setLevel(level)

    # Rotating file handler
    fh = RotatingFileHandler(LOG_PATH, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    fh.setFormatter(fmt)
    root.addHandler(fh)

    # Stream handler — stdout (suppressed when running as windowless exe)
    if sys.stdout and sys.stdout.isatty():
        sh = logging.StreamHandler(sys.stdout)
        sh.setFormatter(fmt)
        root.addHandler(sh)


def get_log_path() -> Path:
    return LOG_PATH
