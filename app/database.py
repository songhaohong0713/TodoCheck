from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Iterator


@dataclass(frozen=True)
class Todo:
    id: int
    title: str
    completed: bool
    plan_date: str
    created_at: str
    completed_at: str | None


class TodoDatabase:
    def __init__(self, path: Path | None = None) -> None:
        self.path = path or self._default_path()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    @staticmethod
    def _default_path() -> Path:
        local_app_data = os.getenv("LOCALAPPDATA")
        if local_app_data:
            return Path(local_app_data) / "DailyTodo" / "todo.db"
        return Path.home() / ".daily_todo" / "todo.db"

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
                    completed_at TEXT
                )
                """
            )

    def list_for_date(self, plan_date: date) -> list[Todo]:
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, title, completed, plan_date, created_at, completed_at
                FROM todos
                WHERE plan_date = ?
                ORDER BY completed ASC, id DESC
                """,
                (plan_date.isoformat(),),
            ).fetchall()
        return [self._to_todo(row) for row in rows]

    def list_for_today_dashboard(self, today: date) -> list[Todo]:
        """Return today's tasks plus every unfinished task from an earlier date."""
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, title, completed, plan_date, created_at, completed_at
                FROM todos
                WHERE plan_date = ? OR (plan_date < ? AND completed = 0)
                ORDER BY
                    CASE WHEN plan_date < ? THEN 0 ELSE 1 END,
                    plan_date ASC,
                    completed ASC,
                    id DESC
                """,
                (today.isoformat(), today.isoformat(), today.isoformat()),
            ).fetchall()
        return [self._to_todo(row) for row in rows]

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
