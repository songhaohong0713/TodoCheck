from __future__ import annotations

import logging
import sqlite3
from datetime import date, datetime, timedelta
from math import ceil
from typing import Callable

from PySide6.QtCore import QEvent, QTimer, Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
    QApplication,
    QMessageBox,
)

from app.calendar_view import CalendarView
from app.database import TodoDatabase
from app.models import Todo
from app.styles import HEADING_FONT_SIZE, load_fonts, panel_stylesheet, pixel_font
from app.task_row import TaskRow
from app.task_service import TaskService


logger = logging.getLogger(__name__)


class TodoPanel(QWidget):
    dismiss_requested = Signal()
    window_deactivated = Signal()
    tasks_changed = Signal()
    completion_changed = Signal(int, bool)
    PANEL_WIDTH = 334
    PANEL_HEIGHT = 480

    def event(self, event: QEvent) -> bool:
        if event.type() == QEvent.Type.WindowDeactivate:
            self.window_deactivated.emit()
        return super().event(event)

    def __init__(
        self,
        database: TodoDatabase,
        task_service: TaskService | None = None,
        *,
        today_provider: Callable[[], date] | None = None,
        now_provider: Callable[[], datetime] | None = None,
        error_notifier: Callable[[str], None] | None = None,
        parent=None,
    ) -> None:
        super().__init__(parent, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.database = database
        self.task_service = task_service or TaskService()
        self._today_provider = today_provider or date.today
        self._now_provider = now_provider or datetime.now
        self._error_notifier = error_notifier or self._show_database_error
        self._today = self._today_provider()
        self.selected_date = self._today
        self._rows: list[TaskRow] = []
        self._section_rows: dict[str, list[TaskRow]] = {}
        self._deleted_id: int | None = None
        self._abandoned_id: int | None = None
        self._undo_deadline: datetime | None = None
        self.setFixedWidth(self.PANEL_WIDTH)
        self.setObjectName("outerFrame")
        self.setStyleSheet(panel_stylesheet(load_fonts()))
        self._build_ui()
        self.refresh()

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 6, 6, 6)
        wood_inner = QWidget(objectName="woodInner")
        outer.addWidget(wood_inner)
        wood_layout = QVBoxLayout(wood_inner)
        wood_layout.setContentsMargins(4, 4, 4, 4)
        paper = QWidget(objectName="paper")
        wood_layout.addWidget(paper)
        layout = QVBoxLayout(paper)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(8)

        header = QHBoxLayout()
        self.heading = QLabel("今日任务", objectName="heading")
        self.heading.setFont(pixel_font(load_fonts(), HEADING_FONT_SIZE, bold=True))
        header.addWidget(self.heading)
        header.addStretch()
        self.calendar_button = QPushButton("▦", objectName="calendarButton")
        self.calendar_button.setAccessibleName("打开日历")
        self.calendar_button.clicked.connect(self.toggle_calendar)
        header.addWidget(self.calendar_button)
        layout.addLayout(header)
        self.header_divider = QFrame(objectName="headerDivider")
        self.header_divider.setFixedHeight(3)
        layout.addWidget(self.header_divider)

        self.stack = QStackedWidget()
        layout.addWidget(self.stack, 1)
        self.list_content = QWidget(objectName="listPage")
        list_layout = QVBoxLayout(self.list_content)
        list_layout.setContentsMargins(0, 0, 0, 0)
        list_layout.setSpacing(7)
        self.addStack = QStackedWidget(objectName="addStack")
        self.add_button = QPushButton("＋ 添加任务", objectName="addButton")
        self.add_button.clicked.connect(self.enter_add_mode)
        self.addStack.addWidget(self.add_button)
        self.addEditorPage = QWidget(objectName="addEditorPage")
        add_row = QHBoxLayout(self.addEditorPage)
        add_row.setContentsMargins(4, 4, 4, 4)
        add_row.setSpacing(4)
        self.add_input = QLineEdit(objectName="addEditor")
        self.add_input.setPlaceholderText("输入任务…")
        self.add_input.returnPressed.connect(self.add_task)
        self.add_input.installEventFilter(self)
        self.addConfirmButton = QPushButton("✓", objectName="addConfirmButton")
        self.addConfirmButton.setAccessibleName("确认添加任务")
        self.addConfirmButton.clicked.connect(self.add_task)
        self.addCancelButton = QPushButton("×", objectName="addCancelButton")
        self.addCancelButton.setAccessibleName("取消添加任务")
        self.addCancelButton.clicked.connect(self.exit_add_mode)
        add_row.addWidget(self.add_input, 1)
        add_row.addWidget(self.addConfirmButton)
        add_row.addWidget(self.addCancelButton)
        self.addStack.addWidget(self.addEditorPage)
        self.addStack.setCurrentWidget(self.add_button)
        self.scroll = QScrollArea()
        self.scroll.setObjectName("taskScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.viewport().setObjectName("taskViewport")
        self.rows_host = QWidget(objectName="rowsHost")
        self.rows_layout = QVBoxLayout(self.rows_host)
        self.rows_layout.setSizeConstraint(QLayout.SizeConstraint.SetMinAndMaxSize)
        self.rows_layout.setContentsMargins(0, 0, 0, 0)
        self.rows_layout.setSpacing(6)
        self.rows_layout.addStretch()
        self.scroll.setWidget(self.rows_host)
        list_layout.addWidget(self.scroll, 1)
        list_layout.addWidget(self.addStack)
        self.stack.addWidget(self.list_content)

        self.calendar = CalendarView(today_provider=self._today_provider)
        self.calendar.date_selected.connect(self.show_date)
        self.calendar.currentPageChanged.connect(self._refresh_calendar_statuses)
        self.stack.addWidget(self.calendar)

        self.undo_bar = QWidget(objectName="undoBar")
        undo_layout = QHBoxLayout(self.undo_bar)
        undo_layout.setContentsMargins(8, 4, 5, 4)
        self.undo_label = QLabel("任务已删除", objectName="undoLabel")
        undo_layout.addWidget(self.undo_label)
        undo_layout.addStretch()
        undo_button = QPushButton("撤销")
        undo_button.clicked.connect(self.undo_delete)
        undo_layout.addWidget(undo_button)
        self.undo_bar.hide()
        layout.addWidget(self.undo_bar)
        self.undo_timer = QTimer(self)
        self.undo_timer.setSingleShot(True)
        self.undo_timer.setInterval(5000)
        self.undo_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.undo_timer.timeout.connect(self._expire_undo)
        self.resize(self.PANEL_WIDTH, self.PANEL_HEIGHT)

    def show_today(self) -> None:
        self.selected_date = self._today_provider()
        self.stack.setCurrentWidget(self.list_content)
        self.calendar_button.setAccessibleName("打开日历")
        self.refresh()

    def show_date(self, selected: date) -> None:
        if selected > self._today_provider():
            return
        self.selected_date = selected
        self.stack.setCurrentWidget(self.list_content)
        self.calendar_button.setAccessibleName("打开日历")
        self.refresh()

    def show_calendar(self) -> None:
        today = self._today_provider()
        self.calendar.setCurrentPage(today.year, today.month)
        self.calendar.refresh_today()
        self._refresh_calendar_statuses()
        self.stack.setCurrentWidget(self.calendar)
        self.heading.setText("任务日历")
        self.calendar_button.setAccessibleName("返回今日任务")

    def toggle_calendar(self) -> None:
        if self.stack.currentWidget() is self.calendar:
            self.show_today()
        else:
            self.show_calendar()

    def refresh_for_new_day(self) -> None:
        """Move both task and calendar views onto the new live date boundary."""
        self.calendar.refresh_today()
        self.calendar.setCurrentPage(
            self._today_provider().year, self._today_provider().month
        )
        self.show_today()

    def refresh(self) -> None:
        current_today = self._today_provider()
        selected_date = self.selected_date
        if selected_date == self._today and current_today != self._today:
            selected_date = current_today
        is_today = selected_date == current_today
        calendar_visible = self.stack.currentWidget() is self.calendar
        try:
            statuses = (
                self.database.month_statuses(
                    self.calendar.yearShown(), self.calendar.monthShown()
                )
                if calendar_visible
                else None
            )
            if is_today:
                groups = self.task_service.group_dashboard(
                    self.database.list_dashboard(current_today), current_today
                )
                sections = (
                    ("historical_unfinished", "历史任务", groups.historical_unfinished, False, True),
                    ("today_created", "今日创建", groups.today_created, False, False),
                )
            else:
                sections = (
                    ("selected_date", "当日任务", self.database.list_for_date(selected_date), True, False),
                )
        except sqlite3.Error:
            self._notify_database_error()
            return

        self.selected_date = selected_date
        self._today = current_today
        if statuses is not None:
            self.calendar.refresh_today()
            self.calendar.set_month_statuses(statuses)
        self._clear_rows()
        self.addStack.setVisible(is_today)
        if not is_today:
            self.exit_add_mode()
        self.heading.setText("今日任务" if is_today else selected_date.strftime("%Y-%m-%d"))
        for key, title, todos, read_only, historical in sections:
            self._add_section(key, title, todos, read_only, historical)

    def add_task(self) -> None:
        title = self.add_input.text().strip()
        if not title:
            self.exit_add_mode()
            return
        if self.selected_date != self._today_provider():
            return
        try:
            self.database.add(title, self._today_provider())
        except sqlite3.Error:
            self._notify_database_error()
            return
        self.add_input.clear()
        self.addStack.setCurrentWidget(self.add_button)
        self.refresh()
        self.tasks_changed.emit()

    def enter_add_mode(self) -> None:
        self.addStack.setCurrentWidget(self.addEditorPage)
        self.add_input.setFocus(Qt.FocusReason.ShortcutFocusReason)

    def exit_add_mode(self) -> None:
        self.add_input.clear()
        self.addStack.setCurrentWidget(self.add_button)

    # Compatibility aliases for integrations created before the public contract.
    def _begin_add(self) -> None:
        self.enter_add_mode()

    def _cancel_add(self) -> None:
        self.exit_add_mode()

    def eventFilter(self, watched, event: QEvent) -> bool:
        if (
            watched is self.add_input
            and event.type() == QEvent.Type.KeyPress
            and event.key() == Qt.Key.Key_Escape
        ):
            self.exit_add_mode()
            return True
        return super().eventFilter(watched, event)

    def task_rows(self) -> list[TaskRow]:
        return list(self._rows)

    def visible_titles(self, section: str) -> list[str]:
        return [row.title for row in self._section_rows.get(section, [])]

    def can_dismiss_from_outside_click(self) -> bool:
        """Return whether a controller may dismiss for an outside pointer press."""
        focused = QApplication.focusWidget()
        add_editor_open = self.addStack.currentWidget() is self.addEditorPage
        return not add_editor_open and not any(
            row.title_edit is focused for row in self._rows
        )

    def request_outside_dismissal(self) -> bool:
        """Emit the controller-facing dismissal request when editing does not own focus."""
        if not self.can_dismiss_from_outside_click():
            return False
        self.dismiss_requested.emit()
        return True

    def undo_delete(self) -> None:
        """Undo the pending delete or abandon shown in the undo bar."""
        if self._deleted_id is None and self._abandoned_id is None:
            return
        try:
            if self._deleted_id is not None:
                self.database.restore(self._deleted_id)
            else:
                self.database.unabandon(self._abandoned_id)
        except sqlite3.Error:
            self._notify_database_error()
            return
        self._deleted_id = None
        self._abandoned_id = None
        self._undo_deadline = None
        self.undo_timer.stop()
        self.undo_bar.hide()
        self.refresh()
        self.tasks_changed.emit()

    def _add_section(
        self,
        key: str,
        title: str,
        todos: tuple[Todo, ...] | list[Todo],
        read_only: bool,
        historical: bool = False,
    ) -> None:
        if not todos:
            self._section_rows[key] = []
            return
        label = QLabel(title, objectName="sectionLabel")
        self.rows_layout.insertWidget(self.rows_layout.count() - 1, label)
        section_rows: list[TaskRow] = []
        for todo in todos:
            row = TaskRow(todo, read_only=read_only, historical=historical)
            row.completion_changed.connect(self._set_completed)
            row.title_changed.connect(self._set_title)
            row.delete_requested.connect(self._delete)
            row.move_to_today_requested.connect(self._move_to_today)
            row.abandon_requested.connect(self._abandon)
            self.rows_layout.insertWidget(self.rows_layout.count() - 1, row)
            self._rows.append(row)
            section_rows.append(row)
        self._section_rows[key] = section_rows

    def _clear_rows(self) -> None:
        while self.rows_layout.count() > 1:
            item = self.rows_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.setParent(None)
                widget.deleteLater()
        self._rows.clear()
        self._section_rows.clear()

    def _set_completed(self, todo_id: int, completed: bool) -> None:
        try:
            self.database.set_completed(todo_id, completed, now=self._now_provider())
        except sqlite3.Error:
            self._notify_database_error()
            self.refresh()
            return
        self.refresh()
        self.completion_changed.emit(todo_id, completed)
        self.tasks_changed.emit()

    def _set_title(self, todo_id: int, title: str) -> None:
        try:
            self.database.update_title(todo_id, title)
        except sqlite3.Error:
            self._notify_database_error()
            self.refresh()
            return
        self.tasks_changed.emit()

    def _delete(self, todo_id: int) -> None:
        deleted_at = self._now_provider()
        try:
            if self._deleted_id is not None:
                self.database.replace_pending_delete(
                    self._deleted_id, todo_id, now=deleted_at
                )
            else:
                self.database.soft_delete(todo_id, now=deleted_at)
        except sqlite3.Error:
            self._notify_database_error()
            self.refresh()
            return
        self._deleted_id = todo_id
        self._abandoned_id = None
        self._show_undo("任务已删除", deleted_at)

    def _move_to_today(self, todo_id: int) -> None:
        try:
            self.database.postpone(todo_id, self._today_provider())
        except sqlite3.Error:
            self._notify_database_error()
            self.refresh()
            return
        self.refresh()
        self.tasks_changed.emit()

    def _abandon(self, todo_id: int) -> None:
        abandoned_at = self._now_provider()
        try:
            if self._deleted_id is not None:
                # A newer undoable action replaces the pending delete: commit it.
                self.database.delete(self._deleted_id)
                self._deleted_id = None
            self.database.abandon(todo_id, now=abandoned_at)
        except sqlite3.Error:
            self._notify_database_error()
            self.refresh()
            return
        self._abandoned_id = todo_id
        self._show_undo("任务已放弃", abandoned_at)

    def _show_undo(self, message: str, started_at: datetime) -> None:
        self.undo_label.setText(message)
        self._undo_deadline = started_at + timedelta(seconds=5)
        self.undo_bar.show()
        self.undo_timer.start()
        self.refresh()
        self.tasks_changed.emit()

    def finalize_pending_actions(self) -> None:
        """Commit a delete still inside its undo window (used at shutdown)."""
        if self._deleted_id is None:
            return
        self.undo_timer.stop()
        try:
            self.database.delete(self._deleted_id)
        except sqlite3.Error:
            logger.error("Cannot finalize pending delete", exc_info=True)
            return
        self._deleted_id = None
        self._undo_deadline = None
        self.undo_bar.hide()

    def _expire_undo(self) -> None:
        now = self._now_provider()
        if self._undo_deadline is not None and now < self._undo_deadline:
            remaining_ms = max(1, ceil((self._undo_deadline - now).total_seconds() * 1000))
            self.undo_timer.start(remaining_ms)
            return
        self.undo_timer.stop()
        if self._deleted_id is not None:
            try:
                self.database.purge_expired_deletions(now)
            except sqlite3.Error:
                self._notify_database_error()
                return
        self._deleted_id = None
        self._abandoned_id = None
        self._undo_deadline = None
        self.undo_bar.hide()
        self.tasks_changed.emit()

    def _refresh_calendar_statuses(self, *_page: int) -> None:
        try:
            statuses = self.database.month_statuses(
                self.calendar.yearShown(), self.calendar.monthShown()
            )
        except sqlite3.Error:
            self._notify_database_error()
            return
        self.calendar.set_month_statuses(statuses)

    def _notify_database_error(self) -> None:
        logger.error("Database operation failed", exc_info=True)
        self._error_notifier(
            "保存任务失败，请检查磁盘空间或稍后重试。"
        )

    def _show_database_error(self, message: str) -> None:
        QMessageBox.warning(self, "TodoCheck", message)
