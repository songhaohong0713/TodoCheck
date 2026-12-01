import plistlib
import sys

import pytest

from app import paths
from app.startup import (
    LaunchAgentStartupManager,
    StartupManager,
    UnsupportedStartupManager,
    create_startup_manager,
    startup_command,
)


class FakeRegistry:
    def __init__(self):
        self.values = {}

    def read(self, path, name):
        return self.values.get((path, name))

    def write(self, path, name, value):
        self.values[(path, name)] = value

    def delete(self, path, name):
        self.values.pop((path, name), None)


def test_windows_data_dir_keeps_historical_location(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert paths.data_dir() == tmp_path / "TodoCheck"
    assert paths.database_path() == tmp_path / "TodoCheck" / "todo.db"
    assert paths.legacy_database_path() == tmp_path / "DailyTodo" / "todo.db"


def test_macos_data_dir_uses_application_support(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.setattr(paths.Path, "home", classmethod(lambda cls: tmp_path))
    assert paths.data_dir() == tmp_path / "Library" / "Application Support" / "TodoCheck"
    assert paths.legacy_database_path() is None


def test_windows_startup_round_trip():
    registry = FakeRegistry()
    manager = StartupManager(registry, command='"py" "main.py"')
    assert not manager.is_enabled()
    manager.set_enabled(True)
    assert manager.is_enabled()
    manager.set_enabled(False)
    assert not manager.is_enabled()


def test_launch_agent_round_trip(tmp_path):
    manager = LaunchAgentStartupManager(tmp_path, arguments=["/app/TodoCheck"])
    assert not manager.is_enabled()
    manager.set_enabled(True)
    with manager.plist_path.open("rb") as handle:
        data = plistlib.load(handle)
    assert data["ProgramArguments"] == ["/app/TodoCheck"]
    assert data["RunAtLoad"] is True
    assert manager.is_enabled()
    manager.set_enabled(False)
    assert not manager.plist_path.exists()
    assert not manager.is_enabled()


def test_launch_agent_ignores_other_installations(tmp_path):
    LaunchAgentStartupManager(tmp_path, arguments=["/old/TodoCheck"]).set_enabled(True)
    assert not LaunchAgentStartupManager(tmp_path, arguments=["/new/TodoCheck"]).is_enabled()


def test_unsupported_platform(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    manager = create_startup_manager()
    assert isinstance(manager, UnsupportedStartupManager)
    assert manager.supported is False
    assert manager.is_enabled() is False
    with pytest.raises(OSError):
        manager.set_enabled(True)


def test_startup_command_quotes_every_argument():
    command = startup_command()
    assert command.startswith('"') and command.endswith('"')
    assert command.endswith('main.py"')
