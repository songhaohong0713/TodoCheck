"""Per-user "launch at login" registration for each supported platform."""

from __future__ import annotations

import plistlib
import shlex
import sys
from pathlib import Path
from typing import Protocol


class StartupBackend(Protocol):
    """Launch-at-login registration.

    ``is_enabled`` reports whether *a* TodoCheck entry exists, even one that
    points at an older location (a recreated venv, a moved folder): such an
    entry still launches something at login, so the menu must show it as on
    and turning it off must remove it. ``repair`` rewrites an existing entry
    to launch the current installation.
    """

    supported: bool

    def is_enabled(self) -> bool: ...
    def set_enabled(self, enabled: bool) -> None: ...
    def repair(self) -> bool: ...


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
        return self.registry.read(self.RUN_KEY, self.VALUE_NAME) is not None

    def set_enabled(self, enabled: bool) -> None:
        if enabled:
            self.registry.write(self.RUN_KEY, self.VALUE_NAME, self.command)
        else:
            self.registry.delete(self.RUN_KEY, self.VALUE_NAME)

    def repair(self) -> bool:
        """Point an existing entry at this installation; True if rewritten."""
        current = self.registry.read(self.RUN_KEY, self.VALUE_NAME)
        if current is None or current == self.command:
            return False
        self.registry.write(self.RUN_KEY, self.VALUE_NAME, self.command)
        return True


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

    def program_arguments(self) -> list[str]:
        """Launch through a guard that removes this plist if the app is gone.

        Deleting TodoCheck.app (dragging it to the Trash) does not remove the
        LaunchAgent, so launchd would keep trying to start a missing program
        at every login. The guard runs the app when it still exists and
        otherwise deletes its own plist, leaving no trace after one login.
        """
        executable = shlex.quote(self.arguments[0])
        command = " ".join(shlex.quote(argument) for argument in self.arguments)
        plist = shlex.quote(str(self.plist_path))
        script = f"if [ -e {executable} ]; then exec {command}; else rm -f {plist}; fi"
        return ["/bin/sh", "-c", script]

    def _plist(self) -> dict:
        return {
            "Label": self.LABEL,
            "ProgramArguments": self.program_arguments(),
            "RunAtLoad": True,
            "ProcessType": "Interactive",
        }

    def is_enabled(self) -> bool:
        # Any plist under our label launches at login, whatever path it holds.
        return self.plist_path.exists()

    def _registered_arguments(self) -> list | None:
        try:
            with self.plist_path.open("rb") as handle:
                data = plistlib.load(handle)
        except (OSError, plistlib.InvalidFileException, ValueError):
            return None
        return data.get("ProgramArguments") if isinstance(data, dict) else None

    def repair(self) -> bool:
        """Point an existing plist at this installation; True if rewritten."""
        if not self.plist_path.exists():
            return False
        if self._registered_arguments() == self.program_arguments():
            return False
        self.set_enabled(True)
        return True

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

    def repair(self) -> bool:
        return False


def create_startup_manager() -> StartupBackend:
    if sys.platform == "win32":
        return StartupManager()
    if sys.platform == "darwin":
        return LaunchAgentStartupManager()
    return UnsupportedStartupManager()
