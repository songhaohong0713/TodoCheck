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
    assert paths.legacy_database_paths()[0] == tmp_path / "DailyTodo" / "todo.db"


def test_macos_data_dir_uses_application_support(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.setattr(paths.Path, "home", classmethod(lambda cls: tmp_path))
    assert paths.data_dir() == tmp_path / "Library" / "Application Support" / "TodoCheck"
    assert paths.legacy_database_paths() == [tmp_path / ".todocheck" / "todo.db"]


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
    assert data["ProgramArguments"] == manager.program_arguments()
    assert data["ProgramArguments"][:2] == ["/bin/sh", "-c"]
    assert "'/app/TodoCheck'" not in data["ProgramArguments"][2]  # plain paths need no quotes
    assert "/app/TodoCheck" in data["ProgramArguments"][2]
    assert data["RunAtLoad"] is True
    assert manager.is_enabled()
    manager.set_enabled(False)
    assert not manager.plist_path.exists()
    assert not manager.is_enabled()


def test_stale_launch_agent_counts_as_enabled_and_can_be_removed(tmp_path):
    LaunchAgentStartupManager(tmp_path, arguments=["/old/TodoCheck"]).set_enabled(True)
    manager = LaunchAgentStartupManager(tmp_path, arguments=["/new/TodoCheck"])
    assert manager.is_enabled()
    manager.set_enabled(False)
    assert not manager.plist_path.exists()


def test_launch_agent_repair_points_entry_at_current_install(tmp_path):
    LaunchAgentStartupManager(tmp_path, arguments=["/old/TodoCheck"]).set_enabled(True)
    manager = LaunchAgentStartupManager(tmp_path, arguments=["/new/TodoCheck"])
    assert manager.repair() is True
    with manager.plist_path.open("rb") as handle:
        assert plistlib.load(handle)["ProgramArguments"] == manager.program_arguments()
    assert manager.repair() is False


def test_launch_agent_repair_never_creates_an_entry(tmp_path):
    manager = LaunchAgentStartupManager(tmp_path, arguments=["/new/TodoCheck"])
    assert manager.repair() is False
    assert not manager.plist_path.exists()


def test_unreadable_launch_agent_still_counts_as_enabled(tmp_path):
    manager = LaunchAgentStartupManager(tmp_path, arguments=["/new/TodoCheck"])
    tmp_path.mkdir(exist_ok=True)
    manager.plist_path.write_bytes(b"not a plist")
    assert manager.is_enabled()
    assert manager.repair() is True
    assert manager._registered_arguments() == manager.program_arguments()


def test_stale_windows_entry_counts_as_enabled_and_is_repaired():
    registry = FakeRegistry()
    StartupManager(registry, command='"old" "main.py"').set_enabled(True)
    manager = StartupManager(registry, command='"new" "main.py"')
    assert manager.is_enabled()
    assert manager.repair() is True
    assert registry.read(StartupManager.RUN_KEY, StartupManager.VALUE_NAME) == '"new" "main.py"'
    manager.set_enabled(False)
    assert not manager.is_enabled()


def test_unsupported_platform(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    manager = create_startup_manager()
    assert isinstance(manager, UnsupportedStartupManager)
    assert manager.supported is False
    assert manager.is_enabled() is False
    assert manager.repair() is False
    with pytest.raises(OSError):
        manager.set_enabled(True)


def test_startup_command_quotes_every_argument():
    command = startup_command()
    assert command.startswith('"') and command.endswith('"')
    assert command.endswith('main.py"')


@pytest.fixture
def mac_home(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.setattr(paths.Path, "home", classmethod(lambda cls: tmp_path))
    return tmp_path


def test_macos_copies_database_from_old_dotdir(mac_home):
    from datetime import date

    from app.database import TodoDatabase

    old = TodoDatabase(mac_home / ".todocheck" / "todo.db")
    old.add("旧电脑上的任务", date(2026, 11, 30))

    db = TodoDatabase()
    assert db.path == mac_home / "Library" / "Application Support" / "TodoCheck" / "todo.db"
    assert [t.title for t in db.list_for_date(date(2026, 11, 30))] == ["旧电脑上的任务"]
    assert (mac_home / ".todocheck" / "todo.db").exists()  # original kept


def test_existing_new_database_is_not_overwritten(mac_home):
    from datetime import date

    from app.database import TodoDatabase

    TodoDatabase().add("新", date(2026, 12, 1))  # new location already in use
    TodoDatabase(mac_home / ".todocheck" / "todo.db").add("旧", date(2026, 11, 30))
    again = TodoDatabase()
    assert [t.title for t in again.list_for_date(date(2026, 12, 1))] == ["新"]
    assert again.list_for_date(date(2026, 11, 30)) == []


def test_settings_are_copied_once_from_old_dotdir(mac_home):
    old = mac_home / ".todocheck" / "settings.json"
    old.parent.mkdir(parents=True)
    old.write_text('{"pet_x": 10, "pet_y": 20}', encoding="utf-8")
    target = paths.settings_path()
    assert paths.migrate_legacy_settings(target) == old
    assert target.read_text(encoding="utf-8") == old.read_text(encoding="utf-8")
    assert paths.migrate_legacy_settings(target) is None


def _run_guard(manager):
    import subprocess

    arguments = manager.program_arguments()
    return subprocess.run(arguments, capture_output=True, text=True, timeout=10)


@pytest.mark.skipif(sys.platform == "win32", reason="the LaunchAgent guard is a POSIX shell script")
def test_launch_agent_guard_runs_the_app_when_present(tmp_path):
    app = tmp_path / "My Apps" / "TodoCheck"  # path with a space
    app.parent.mkdir()
    marker = tmp_path / "launched"
    app.write_text(f"#!/bin/sh\necho \"$1\" > '{marker}'\n")
    app.chmod(0o755)
    manager = LaunchAgentStartupManager(tmp_path / "agents", arguments=[str(app), "it's main.py"])
    manager.set_enabled(True)
    result = _run_guard(manager)
    assert result.returncode == 0, result.stderr
    assert marker.read_text().strip() == "it's main.py"
    assert manager.plist_path.exists()


@pytest.mark.skipif(sys.platform == "win32", reason="the LaunchAgent guard is a POSIX shell script")
def test_launch_agent_guard_removes_itself_when_app_was_deleted(tmp_path):
    manager = LaunchAgentStartupManager(
        tmp_path / "agents", arguments=[str(tmp_path / "Trash" / "TodoCheck.app" / "TodoCheck")]
    )
    manager.set_enabled(True)
    assert manager.plist_path.exists()
    result = _run_guard(manager)
    assert result.returncode == 0, result.stderr
    assert not manager.plist_path.exists()


def test_old_style_launch_agent_is_upgraded_to_the_guard(tmp_path):
    manager = LaunchAgentStartupManager(tmp_path, arguments=["/app/TodoCheck"])
    tmp_path.mkdir(exist_ok=True)
    with manager.plist_path.open("wb") as handle:
        plistlib.dump({"Label": manager.LABEL, "ProgramArguments": ["/app/TodoCheck"]}, handle)
    assert manager.repair() is True
    assert manager._registered_arguments() == manager.program_arguments()
