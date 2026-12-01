from datetime import date

from app.models import DayStatus, TaskGroups, Todo


class TaskService:
    @staticmethod
    def group_dashboard(todos: list[Todo], today: date) -> TaskGroups:
        key = today.isoformat()
        history = tuple(
            item
            for item in todos
            if item.plan_date < key
            and not item.abandoned
            and (not item.completed or (item.completed_at or "")[:10] == key)
        )
        today_items = tuple(
            item for item in todos if item.plan_date == key and not item.abandoned
        )
        return TaskGroups(history, today_items)

    @staticmethod
    def day_status(todos: list[Todo]) -> DayStatus:
        if not todos:
            return DayStatus.EMPTY
        return (
            DayStatus.COMPLETE
            if all(item.completed for item in todos)
            else DayStatus.INCOMPLETE
        )
