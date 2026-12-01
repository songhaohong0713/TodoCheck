"""Per-user "launch at login" registration for each supported platform."""

from __future__ import annotations

import plistlib
import sys
from pathlib import Path
from typing import Protocol


class StartupBackend(Protocol):
    supported: bool

    def is_enabled(self) -> bool: ...
    def set_enabled(self, enabled: bool) -> None: ...


class RegistryAdapter(Protocol):
    def read(self, path: str, name: str) -> str | None: ...
    def write(self, path: str, name: str, value: str) -> None: ...
    def delete(self, path: str, name: str) -> None: ...


class WindowsRegistry:
    """Minimal HKCU adapter kept injectable for safe tests.

    ``winreg`` is imported lazily so the module still imports off Windows.
    """

    def read(self, path: str, name: str) -> str | None:
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
                value, _ = winreg.QueryValueEx(key, name)
                return str(value)
        except FileNotFoundError:
            return None

    def write(self, path: str, name: str, value: str) -> None:
        import winreg

        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_SET_VALUE) as key:
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)

    def delete(self, path: str, name: str) -> None:
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_SET_VALUE) as key:
                winreg.DeleteValue(key, name)
        except FileNotFoundError:
            pass


def startup_arguments() -> list[str]:
    """Return the argv that relaunches this installation."""
    if getattr(sys, "frozen", False):
        return [str(Path(sys.executable).resolve())]
    python = Path(sys.executable).resolve()
    pythonw = python.with_name("pythonw.exe")
    executable = pythonw if pythonw.exists() else python
    main = Path(__file__).resolve().parents[1] / "main.py"
    return [str(executable), str(main)]


def startup_command() -> str:
    return " ".join(f'"{argument}"' for argument in startup_arguments())


class StartupManager:
    """Windows HKCU Run-key registration."""

    RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
    VALUE_NAME = "TodoCheck"
    supported = True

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


class LaunchAgentStartupManager:
    """macOS per-user LaunchAgent registration."""

    LABEL = "app.todocheck.TodoCheck"
    supported = True

    def __init__(
        self,
        agents_dir: Path | None = None,
        *,
        arguments: list[str] | None = None,
    ) -> None:
        self.agents_dir = agents_dir or Path.home() / "Library" / "LaunchAgents"
        self.arguments = arguments or startup_arguments()

    @property
    def plist_path(self) -> Path:
        return self.agents_dir / f"{self.LABEL}.plist"

    def _plist(self) -> dict:
        return {
            "Label": self.LABEL,
            "ProgramArguments": list(self.arguments),
            "RunAtLoad": True,
            "ProcessType": "Interactive",
        }

    def is_enabled(self) -> bool:
        try:
            with self.plist_path.open("rb") as handle:
                data = plistlib.load(handle)
        except (OSError, plistlib.InvalidFileException, ValueError):
            return False
        return isinstance(data, dict) and data.get("ProgramArguments") == list(self.arguments)

    def set_enabled(self, enabled: bool) -> None:
        if enabled:
            self.agents_dir.mkdir(parents=True, exist_ok=True)
            temporary = self.plist_path.with_name(f"{self.plist_path.name}.tmp")
            with temporary.open("wb") as handle:
                plistlib.dump(self._plist(), handle)
            temporary.replace(self.plist_path)
        else:
            self.plist_path.unlink(missing_ok=True)


class UnsupportedStartupManager:
    """Platforms where launch-at-login is not offered."""

    supported = False

    def is_enabled(self) -> bool:
        return False

    def set_enabled(self, enabled: bool) -> None:
        raise OSError("Launch at login is not supported on this platform")


def create_startup_manager() -> StartupBackend:
    if sys.platform == "win32":
        return StartupManager()
    if sys.platform == "darwin":
        return LaunchAgentStartupManager()
    return UnsupportedStartupManager()
