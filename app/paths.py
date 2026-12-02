"""Per-user storage locations, kept identical to earlier Windows releases."""

from __future__ import annotations

import os
import shutil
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


LEGACY_HOME_DIR_NAME = ".todocheck"


def legacy_data_dirs() -> list[Path]:
    """Earlier data directories to migrate from, in order of preference.

    - ``%LOCALAPPDATA%\\DailyTodo``: the app's name before TodoCheck
      (Windows; kept first so existing Windows upgrades behave as before).
    - ``~/.todocheck``: used by builds before per-platform locations
      (macOS and Linux now use Application Support / XDG directories).
    """
    current = data_dir()
    candidates = []
    local_app_data = os.getenv("LOCALAPPDATA")
    if local_app_data:
        candidates.append(Path(local_app_data) / "DailyTodo")
    candidates.append(Path.home() / LEGACY_HOME_DIR_NAME)
    return [candidate for candidate in candidates if candidate != current]


def legacy_database_paths() -> list[Path]:
    return [directory / "todo.db" for directory in legacy_data_dirs()]


def legacy_settings_paths() -> list[Path]:
    return [directory / "settings.json" for directory in legacy_data_dirs()]


def migrate_legacy_settings(target: Path) -> Path | None:
    """Copy settings from an earlier location when ``target`` has none yet."""
    if target.exists():
        return None
    for legacy in legacy_settings_paths():
        if legacy.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(legacy, target)
            return legacy
    return None


def database_path() -> Path:
    return data_dir() / "todo.db"


def settings_path() -> Path:
    return data_dir() / "settings.json"


def log_dir() -> Path:
    return data_dir() / "logs"
