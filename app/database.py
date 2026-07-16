from __future__ import annotations

import os
import sqlite3
import tempfile
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Iterator

from app.models import DayStatus, Todo


class TodoDatabase:
    def __init__(self, path: Path | None = None) -> None:
        use_default_path = path is None
        self.path = path or self._default_path()
        self.recovery_backup: Path | None = None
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
        local_app_data = os.getenv("LOCALAPPDATA")
        if local_app_data:
            return Path(local_app_data) / "TodoCheck" / "todo.db"
        return Path.home() / ".todocheck" / "todo.db"

    def _copy_legacy_database(self) -> None:
        local_app_data = os.getenv("LOCALAPPDATA")
        if not local_app_data or self.path.exists():
            return
        legacy_path = Path(local_app_data) / "DailyTodo" / "todo.db"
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
        with self._connect() as connection:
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
            columns = {
                row["name"]
                for row in connection.execute("PRAGMA table_info(todos)").fetchall()
            }
            if "deleted_at" not in columns:
                connection.execute("ALTER TABLE todos ADD COLUMN deleted_at TEXT")

    def list_for_date(self, plan_date: date) -> list[Todo]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, title, completed, plan_date, created_at, completed_at
                FROM todos
                WHERE plan_date = ? AND deleted_at IS NULL
                ORDER BY completed ASC, id DESC
                """,
                (plan_date.isoformat(),),
            ).fetchall()
        return [self._to_todo(row) for row in rows]

    def list_dashboard(self, today: date) -> list[Todo]:
        """Return today's tasks plus every unfinished task from an earlier date."""
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, title, completed, plan_date, created_at, completed_at
                FROM todos
                WHERE deleted_at IS NULL
                  AND (plan_date = ? OR (plan_date < ? AND completed = 0))
                ORDER BY
                    CASE WHEN plan_date < ? THEN 0 ELSE 1 END,
                    plan_date ASC,
                    completed ASC,
                    id DESC
                """,
                (today.isoformat(), today.isoformat(), today.isoformat()),
            ).fetchall()
        return [self._to_todo(row) for row in rows]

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
                WHERE deleted_at IS NULL AND plan_date >= ? AND plan_date < ?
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

    def set_completed(self, todo_id: int, completed: bool) -> None:
        completed_at = datetime.now().isoformat(timespec="seconds") if completed else None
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
                SET plan_date = ?, completed = 0, completed_at = NULL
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
        )
