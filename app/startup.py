"""Per-user Windows startup registration."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Protocol

import winreg


class RegistryAdapter(Protocol):
    def read(self, path: str, name: str) -> str | None: ...
    def write(self, path: str, name: str, value: str) -> None: ...
    def delete(self, path: str, name: str) -> None: ...


class WindowsRegistry:
    """Minimal HKCU adapter kept injectable for safe tests."""

    def read(self, path: str, name: str) -> str | None:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
                value, _ = winreg.QueryValueEx(key, name)
                return str(value)
        except FileNotFoundError:
            return None

    def write(self, path: str, name: str, value: str) -> None:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)

    def delete(self, path: str, name: str) -> None:
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, name)
        except FileNotFoundError:
            pass


def startup_command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{Path(sys.executable).resolve()}"'
    python = Path(sys.executable).resolve()
    pythonw = python.with_name("pythonw.exe")
    executable = pythonw if pythonw.exists() else python
    main = Path(__file__).resolve().parents[1] / "main.py"
    return f'"{executable}" "{main}"'


class StartupManager:
    RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
    VALUE_NAME = "TodoCheck"

    def __init__(self, registry: RegistryAdapter | None = None, *, command: str | None = None) -> None:
        self.registry = registry or WindowsRegistry()
        self.command = command or startup_command()

    def is_enabled(self) -> bool:
        return self.registry.read(self.RUN_KEY, self.VALUE_NAME) == self.command

    def set_enabled(self, enabled: bool) -> None:
        if enabled:
            self.registry.write(self.RUN_KEY, self.VALUE_NAME, self.command)
        else:
            self.registry.delete(self.RUN_KEY, self.VALUE_NAME)
