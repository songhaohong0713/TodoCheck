import os
import sqlite3
from datetime import date

import pytest

from app import database as database_module
from app.database import SCHEMA_VERSION, TodoDatabase


def _user_version(path):
    with sqlite3.connect(path) as connection:
        return connection.execute("PRAGMA user_version").fetchone()[0]


def _columns(path):
    with sqlite3.connect(path) as connection:
        return {row[1] for row in connection.execute("PRAGMA table_info(todos)")}


def _indexes(path):
    with sqlite3.connect(path) as connection:
        return {row[1] for row in connection.execute("PRAGMA index_list(todos)")}


def _create_legacy(path, *, with_deleted_at):
    deleted = ", deleted_at TEXT" if with_deleted_at else ""
    with sqlite3.connect(path) as connection:
        connection.execute(
            f"""CREATE TABLE todos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                completed INTEGER NOT NULL DEFAULT 0,
                plan_date TEXT NOT NULL,
                created_at TEXT NOT NULL,
                completed_at TEXT{deleted})"""
        )
        connection.execute(
            "INSERT INTO todos (title, plan_date, created_at) VALUES (?, ?, ?)",
            ("老任务", "2026-11-20", "2026-11-20T08:00:00"),
        )


def test_fresh_database_is_created_at_latest_version_without_backup(tmp_path):
    db = TodoDatabase(tmp_path / "todo.db")
    assert _user_version(db.path) == SCHEMA_VERSION
    assert "deleted_at" in _columns(db.path)
    assert "idx_todos_plan_date" in _indexes(db.path)
    assert db.migration_backup is None
    assert list(tmp_path.glob("*.backup-*")) == []


@pytest.mark.parametrize("with_deleted_at", [False, True])
def test_legacy_database_is_upgraded_and_backed_up(tmp_path, with_deleted_at):
    path = tmp_path / "todo.db"
    _create_legacy(path, with_deleted_at=with_deleted_at)

    db = TodoDatabase(path)

    assert _user_version(path) == SCHEMA_VERSION
    assert "deleted_at" in _columns(path)
    assert "idx_todos_plan_date" in _indexes(path)
    assert [todo.title for todo in db.list_for_date(date(2026, 11, 20))] == ["老任务"]
    assert db.migration_backup is not None and db.migration_backup.exists()
    assert _user_version(db.migration_backup) == 0
    assert "idx_todos_plan_date" not in _indexes(db.migration_backup)


def test_reopening_current_database_does_not_back_up_again(tmp_path):
    path = tmp_path / "todo.db"
    _create_legacy(path, with_deleted_at=True)
    TodoDatabase(path)
    again = TodoDatabase(path)
    assert again.migration_backup is None
    assert len(list(tmp_path.glob("todo.backup-*.db"))) == 1


def test_failed_migration_rolls_back(tmp_path, monkeypatch):
    path = tmp_path / "todo.db"
    _create_legacy(path, with_deleted_at=False)

    def broken(connection):
        connection.execute("CREATE INDEX idx_todos_plan_date ON todos(plan_date)")
        raise RuntimeError("migration bug")

    monkeypatch.setitem(database_module.MIGRATIONS, 2, broken)
    with pytest.raises(RuntimeError):
        TodoDatabase(path)
    assert _user_version(path) == 0
    assert "idx_todos_plan_date" not in _indexes(path)
    assert "deleted_at" not in _columns(path)


def test_newer_schema_is_left_untouched(tmp_path):
    path = tmp_path / "todo.db"
    TodoDatabase(path)
    with sqlite3.connect(path) as connection:
        connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION + 5}")
    db = TodoDatabase(path)
    assert _user_version(path) == SCHEMA_VERSION + 5
    assert db.migration_backup is None


def test_old_migration_backups_are_pruned(tmp_path, monkeypatch):
    path = tmp_path / "todo.db"
    monkeypatch.setattr(database_module, "MAX_MIGRATION_BACKUPS", 2)
    for index in range(4):
        stale = tmp_path / f"todo.backup-v0-2026010{index}-000000.db"
        stale.write_bytes(b"")
        os.utime(stale, (index, index))
    _create_legacy(path, with_deleted_at=True)
    db = TodoDatabase(path)
    remaining = sorted(item.name for item in tmp_path.glob("todo.backup-*.db"))
    assert len(remaining) == 2
    assert db.migration_backup.name in remaining


def test_corrupt_file_is_still_recovered(tmp_path):
    path = tmp_path / "todo.db"
    path.write_bytes(b"this is not sqlite" * 100)
    db = TodoDatabase(path)
    assert db.recovery_backup is not None and db.recovery_backup.exists()
    assert _user_version(path) == SCHEMA_VERSION
