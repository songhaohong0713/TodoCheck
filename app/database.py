from __future__ import annotations

import logging
import sqlite3
import tempfile
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Iterator

from app import paths
from app.models import DayStatus, Todo


logger = logging.getLogger(__name__)

SCHEMA_VERSION = 2
MAX_MIGRATION_BACKUPS = 3


def _column_names(connection: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in connection.execute(f"PRAGMA table_info({table})")}


def _migrate_v1(connection: sqlite3.Connection) -> None:
    """Base table; also patches pre-versioning files lacking ``deleted_at``."""
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS todos (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            completed INTEGER NOT NULL DEFAULT 0,
            plan_date TEXT NOT NULL,
            created_at TEXT NOT NULL,
            completed_at TEXT,
            deleted_at TEXT
        )
        """
    )
    if "deleted_at" not in _column_names(connection, "todos"):
        connection.execute("ALTER TABLE todos ADD COLUMN deleted_at TEXT")


def _migrate_v2(connection: sqlite3.Connection) -> None:
    """Abandoned tasks and lookup indexes."""
    if "abandoned_at" not in _column_names(connection, "todos"):
        connection.execute("ALTER TABLE todos ADD COLUMN abandoned_at TEXT")
    connection.execute(
        "CREATE INDEX IF NOT EXISTS idx_todos_plan_date ON todos(plan_date)"
    )


MIGRATIONS = {1: _migrate_v1, 2: _migrate_v2}


class TodoDatabase:
    def __init__(self, path: Path | None = None) -> None:
        use_default_path = path is None
        self.path = path or self._default_path()
        self.recovery_backup: Path | None = None
        self.migration_backup: Path | None = None
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if use_default_path:
            self._copy_legacy_database()
        try:
            self._initialize()
        except sqlite3.DatabaseError as error:
            if not self._is_corrupt_database(error):
                raise
            self._recover_corrupt_database()
            self._initialize()

    @staticmethod
    def _default_path() -> Path:
        return paths.database_path()

    def _copy_legacy_database(self) -> None:
        legacy_path = paths.legacy_database_path()
        if legacy_path is None or self.path.exists():
            return
        if legacy_path.exists():
            temporary_file = tempfile.NamedTemporaryFile(
                dir=self.path.parent,
                prefix=f"{self.path.name}.migration-",
                suffix=".tmp",
                delete=False,
            )
            temporary_path = Path(temporary_file.name)
            temporary_file.close()
            source: sqlite3.Connection | None = None
            destination: sqlite3.Connection | None = None
            try:
                try:
                    source = sqlite3.connect(legacy_path)
                    destination = sqlite3.connect(temporary_path)
                    source.backup(destination)
                finally:
                    if destination is not None:
                        destination.close()
                    if source is not None:
                        source.close()
                temporary_path.replace(self.path)
            except BaseException:
                temporary_path.unlink(missing_ok=True)
                raise

    def _recover_corrupt_database(self) -> None:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = self.path.with_name(f"todo.corrupt-{stamp}.db")
        suffix = 1
        while backup.exists():
            backup = self.path.with_name(f"todo.corrupt-{stamp}-{suffix}.db")
            suffix += 1
        self.path.replace(backup)
        self.recovery_backup = backup

    def _is_corrupt_database(self, error: sqlite3.DatabaseError) -> bool:
        corruption_codes = {
            code
            for code in (
                getattr(sqlite3, "SQLITE_CORRUPT", None),
                getattr(sqlite3, "SQLITE_NOTADB", None),
            )
            if code is not None
        }
        if getattr(error, "sqlite_errorcode", None) in corruption_codes:
            return True

        corruption_messages = ("file is not a database", "database disk image is malformed")
        if any(message in str(error).lower() for message in corruption_messages):
            return True

        try:
            with self._connect() as connection:
                result = connection.execute("PRAGMA integrity_check").fetchone()
        except sqlite3.DatabaseError as check_error:
            return (
                getattr(check_error, "sqlite_errorcode", None) in corruption_codes
                or any(
                    message in str(check_error).lower()
                    for message in corruption_messages
                )
            )
        return result is not None and result[0] != "ok"

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize(self) -> None:
        """Bring the schema up to ``SCHEMA_VERSION`` through ordered migrations.

        ``PRAGMA user_version`` records the applied version. Databases created
        before versioning report 0 and are upgraded by every migration, each
        written to be idempotent against those historical layouts.
        """
        connection = sqlite3.connect(self.path, isolation_level=None)
        try:
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            has_todos = (
                connection.execute(
                    "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'todos'"
                ).fetchone()
                is not None
            )
        finally:
            connection.close()

        if version > SCHEMA_VERSION:
            logger.warning(
                "Database schema v%s is newer than this build (v%s); opening as-is",
                version,
                SCHEMA_VERSION,
            )
            return
        if version == SCHEMA_VERSION:
            return
        if has_todos:
            self.migration_backup = self._backup_before_migration(version)

        connection = sqlite3.connect(self.path, isolation_level=None)
        connection.row_factory = sqlite3.Row
        try:
            connection.execute("BEGIN IMMEDIATE")
            try:
                for target in range(version + 1, SCHEMA_VERSION + 1):
                    MIGRATIONS[target](connection)
                    connection.execute(f"PRAGMA user_version = {target}")
                connection.execute("COMMIT")
            except BaseException:
                connection.execute("ROLLBACK")
                raise
        finally:
            connection.close()
        logger.info("Database migrated from schema v%s to v%s", version, SCHEMA_VERSION)

    def _backup_before_migration(self, version: int) -> Path:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = self.path.with_name(f"{self.path.stem}.backup-v{version}-{stamp}.db")
        suffix = 1
        while backup.exists():
            backup = self.path.with_name(
                f"{self.path.stem}.backup-v{version}-{stamp}-{suffix}.db"
            )
            suffix += 1
        source = sqlite3.connect(self.path)
        try:
            destination = sqlite3.connect(backup)
            try:
                source.backup(destination)
            finally:
                destination.close()
        finally:
            source.close()
        logger.info("Backed up schema v%s database to %s", version, backup)
        self._prune_migration_backups()
        return backup

    def _prune_migration_backups(self) -> None:
        backups = sorted(
            self.path.parent.glob(f"{self.path.stem}.backup-v*.db"),
            key=lambda item: item.stat().st_mtime,
        )
        for stale in backups[:-MAX_MIGRATION_BACKUPS]:
            try:
                stale.unlink()
            except OSError:
                logger.warning("Cannot remove old backup %s", stale, exc_info=True)

    def list_for_date(self, plan_date: date) -> list[Todo]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, title, completed, plan_date, created_at, completed_at, abandoned_at
                FROM todos
                WHERE plan_date = ? AND deleted_at IS NULL
                ORDER BY completed ASC, id DESC
                """,
                (plan_date.isoformat(),),
            ).fetchall()
        return [self._to_todo(row) for row in rows]

    def list_dashboard(self, today: date) -> list[Todo]:
        """Return today's tasks plus earlier tasks still open or finished today.

        Earlier tasks completed today stay listed (checked) until the day ends
        so finishing one gives visible feedback instead of making it vanish.
        Abandoned tasks are excluded.
        """
        key = today.isoformat()
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, title, completed, plan_date, created_at, completed_at, abandoned_at
                FROM todos
                WHERE deleted_at IS NULL
                  AND abandoned_at IS NULL
                  AND (
                    plan_date = :today
                    OR (
                      plan_date < :today
                      AND (completed = 0 OR substr(completed_at, 1, 10) = :today)
                    )
                  )
                ORDER BY
                    CASE WHEN plan_date < :today THEN 0 ELSE 1 END,
                    completed ASC,
                    plan_date ASC,
                    id DESC
                """,
                {"today": key},
            ).fetchall()
        return [self._to_todo(row) for row in rows]

    def has_unfinished_on(self, day: date) -> bool:
        """Whether ``day`` itself still has open (not abandoned) tasks."""
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT EXISTS (
                    SELECT 1 FROM todos
                    WHERE plan_date = ? AND completed = 0
                      AND deleted_at IS NULL AND abandoned_at IS NULL
                )
                """,
                (day.isoformat(),),
            ).fetchone()
        return bool(row[0])

    def month_statuses(self, year: int, month: int) -> dict[date, DayStatus]:
        """Return the completion marker for every non-empty day in a month."""
        start = date(year, month, 1)
        end = date(year + (month == 12), month % 12 + 1, 1)
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT plan_date, COUNT(*) AS task_count,
                       SUM(completed) AS completed_count
                FROM todos
                WHERE deleted_at IS NULL AND abandoned_at IS NULL
                  AND plan_date >= ? AND plan_date < ?
                GROUP BY plan_date
                """,
                (start.isoformat(), end.isoformat()),
            ).fetchall()
        return {
            date.fromisoformat(row["plan_date"]): (
                DayStatus.COMPLETE
                if row["completed_count"] == row["task_count"]
                else DayStatus.INCOMPLETE
            )
            for row in rows
        }

    def list_for_today_dashboard(self, today: date) -> list[Todo]:
        """Compatibility alias for callers predating the TodoCheck storage API."""
        return self.list_dashboard(today)

    def add(self, title: str, plan_date: date) -> int:
        now = datetime.now().isoformat(timespec="seconds")
        with self._connect() as connection:
            cursor = connection.execute(
                "INSERT INTO todos (title, plan_date, created_at) VALUES (?, ?, ?)",
                (title.strip(), plan_date.isoformat(), now),
            )
            return int(cursor.lastrowid)

    def update_title(self, todo_id: int, title: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE todos SET title = ? WHERE id = ?",
                (title.strip(), todo_id),
            )

    def set_completed(
        self, todo_id: int, completed: bool, now: datetime | None = None
    ) -> None:
        completed_at = (
            (now or datetime.now()).isoformat(timespec="seconds") if completed else None
        )
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE todos
                SET completed = ?,
                    completed_at = CASE
                        WHEN ? = 1 THEN COALESCE(completed_at, ?)
                        ELSE NULL
                    END
                WHERE id = ?
                """,
                (int(completed), int(completed), completed_at, todo_id),
            )

    def delete(self, todo_id: int) -> None:
        with self._connect() as connection:
            connection.execute("DELETE FROM todos WHERE id = ?", (todo_id,))

    def soft_delete(self, todo_id: int, now: datetime | None = None) -> None:
        stamp = (now or datetime.now()).isoformat(timespec="seconds")
        with self._connect() as connection:
            connection.execute(
                "UPDATE todos SET deleted_at = ? WHERE id = ?",
                (stamp, todo_id),
            )

    def replace_pending_delete(
        self, previous_id: int, todo_id: int, now: datetime | None = None
    ) -> None:
        """Finalize the previous deletion and stage the next one atomically."""
        stamp = (now or datetime.now()).isoformat(timespec="seconds")
        with self._connect() as connection:
            connection.execute("DELETE FROM todos WHERE id = ?", (previous_id,))
            connection.execute(
                "UPDATE todos SET deleted_at = ? WHERE id = ?", (stamp, todo_id)
            )

    def abandon(self, todo_id: int, now: datetime | None = None) -> None:
        """Drop a task from active lists while keeping it in its day's history."""
        stamp = (now or datetime.now()).isoformat(timespec="seconds")
        with self._connect() as connection:
            connection.execute(
                "UPDATE todos SET abandoned_at = ? WHERE id = ?", (stamp, todo_id)
            )

    def unabandon(self, todo_id: int) -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE todos SET abandoned_at = NULL WHERE id = ?", (todo_id,)
            )

    def restore(self, todo_id: int) -> None:
        with self._connect() as connection:
            connection.execute(
                "UPDATE todos SET deleted_at = NULL WHERE id = ?",
                (todo_id,),
            )

    def purge_expired_deletions(self, now: datetime) -> None:
        cutoff = (now - timedelta(seconds=5)).isoformat(timespec="seconds")
        with self._connect() as connection:
            connection.execute(
                "DELETE FROM todos WHERE deleted_at IS NOT NULL AND deleted_at <= ?",
                (cutoff,),
            )

    def postpone(self, todo_id: int, target_date: date) -> None:
        with self._connect() as connection:
            connection.execute(
                """
                UPDATE todos
                SET plan_date = ?, completed = 0, completed_at = NULL,
                    abandoned_at = NULL
                WHERE id = ?
                """,
                (target_date.isoformat(), todo_id),
            )

    @staticmethod
    def _to_todo(row: sqlite3.Row) -> Todo:
        return Todo(
            id=row["id"],
            title=row["title"],
            completed=bool(row["completed"]),
            plan_date=row["plan_date"],
            created_at=row["created_at"],
            completed_at=row["completed_at"],
            abandoned=row["abandoned_at"] is not None,
        )
