"""Per-user storage locations, kept identical to earlier Windows releases."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_DIR_NAME = "TodoCheck"


def data_dir() -> Path:
    """Return the directory holding the database, settings, and logs.

    Windows keeps the historical ``%LOCALAPPDATA%\\TodoCheck`` location so that
    existing installs keep their data.
    """
    local_app_data = os.getenv("LOCALAPPDATA")
    if sys.platform == "win32" and local_app_data:
        return Path(local_app_data) / APP_DIR_NAME
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_DIR_NAME
    if local_app_data:
        return Path(local_app_data) / APP_DIR_NAME
    xdg = os.getenv("XDG_DATA_HOME")
    if xdg:
        return Path(xdg) / APP_DIR_NAME
    return Path.home() / ".todocheck"


def legacy_database_path() -> Path | None:
    """Return the pre-rename DailyTodo database location, if one could exist."""
    local_app_data = os.getenv("LOCALAPPDATA")
    if not local_app_data:
        return None
    return Path(local_app_data) / "DailyTodo" / "todo.db"


def database_path() -> Path:
    return data_dir() / "todo.db"


def settings_path() -> Path:
    return data_dir() / "settings.json"


def log_dir() -> Path:
    return data_dir() / "logs"
