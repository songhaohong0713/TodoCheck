from dataclasses import dataclass
from enum import Enum


@dataclass(frozen=True)
class Todo:
    id: int
    title: str
    completed: bool
    plan_date: str
    created_at: str
    completed_at: str | None
    abandoned: bool = False


@dataclass(frozen=True)
class TaskGroups:
    historical_unfinished: tuple[Todo, ...]
    today_created: tuple[Todo, ...]


class DayStatus(Enum):
    EMPTY = "empty"
    INCOMPLETE = "incomplete"
    COMPLETE = "complete"
