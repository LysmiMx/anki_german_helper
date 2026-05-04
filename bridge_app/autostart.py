"""
autostart.py — Add / remove the Bridge from Windows autostart via the registry.

Uses HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run so no admin rights needed.
On non-Windows systems, these functions are no-ops.
"""
from __future__ import annotations

import sys
import logging

APP_KEY = "GermanAnkiHelperBridge"
REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"  # raw string — backslashes intentional

logger = logging.getLogger(__name__)


def _get_winreg():
    if sys.platform != "win32":
        return None
    try:
        import winreg  # noqa: PLC0415
        return winreg
    except ImportError:
        return None


def is_autostart_enabled() -> bool:
    winreg = _get_winreg()
    if not winreg:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_PATH, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, APP_KEY)
            return True
    except FileNotFoundError:
        return False
    except OSError:
        return False


def enable_autostart(exe_path: str) -> bool:
    """Register exe_path to run at Windows login. Returns True on success."""
    winreg = _get_winreg()
    if not winreg:
        logger.warning("autostart: winreg not available (non-Windows?)")
        return False
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, REG_PATH, 0, winreg.KEY_SET_VALUE
        ) as key:
            winreg.SetValueEx(key, APP_KEY, 0, winreg.REG_SZ, f'"{exe_path}"')
        logger.info("Autostart enabled: %s", exe_path)
        return True
    except OSError as exc:
        logger.error("Failed to enable autostart: %s", exc)
        return False


def disable_autostart() -> bool:
    """Remove Bridge from autostart. Returns True on success."""
    winreg = _get_winreg()
    if not winreg:
        return False
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, REG_PATH, 0, winreg.KEY_SET_VALUE
        ) as key:
            winreg.DeleteValue(key, APP_KEY)
        logger.info("Autostart disabled.")
        return True
    except FileNotFoundError:
        return True  # already absent
    except OSError as exc:
        logger.error("Failed to disable autostart: %s", exc)
        return False
