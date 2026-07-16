from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLineEdit, QPushButton, QWidget

from app.models import Todo


class TaskRow(QWidget):
    completion_changed = Signal(int, bool)
    title_changed = Signal(int, str)
    delete_requested = Signal(int)

    def __init__(self, todo: Todo, *, read_only: bool = False, parent=None) -> None:
        super().__init__(parent)
        self.todo_id = todo.id
        self.is_read_only = read_only
        self.setObjectName("taskRow")

        layout = QHBoxLayout(self)
        layout.setContentsMargins(7, 5, 5, 5)
        layout.setSpacing(6)
        self.checkbox = QCheckBox()
        self.checkbox.setChecked(todo.completed)
        self.checkbox.setEnabled(not read_only)
        layout.addWidget(self.checkbox)
        self.title_edit = QLineEdit(todo.title)
        self.title_edit.setFrame(False)
        self.title_edit.setReadOnly(read_only)
        layout.addWidget(self.title_edit, 1)
        self.delete_button = QPushButton("删除")
        self.delete_button.setObjectName("deleteButton")
        self.delete_button.setFixedWidth(42)
        self.delete_button.setVisible(not read_only)
        layout.addWidget(self.delete_button)

        self.checkbox.toggled.connect(self._completion_toggled)
        self.title_edit.editingFinished.connect(self._title_finished)
        self.delete_button.clicked.connect(self.request_delete)
        self._set_completed_style(todo.completed)

    @property
    def title(self) -> str:
        return self.title_edit.text()

    def set_completed(self, completed: bool) -> None:
        self.checkbox.setChecked(completed)

    def set_title(self, title: str) -> None:
        self.title_edit.setText(title)
        self._title_finished()

    def request_delete(self) -> None:
        if not self.is_read_only:
            self.delete_requested.emit(self.todo_id)

    def _completion_toggled(self, completed: bool) -> None:
        self._set_completed_style(completed)
        if not self.is_read_only:
            self.completion_changed.emit(self.todo_id, completed)

    def _title_finished(self) -> None:
        title = self.title_edit.text().strip()
        if self.is_read_only:
            return
        if not title:
            self.title_edit.undo()
            return
        self.title_edit.setText(title)
        self.title_changed.emit(self.todo_id, title)

    def _set_completed_style(self, completed: bool) -> None:
        self.setProperty("completed", completed)
        font = self.title_edit.font()
        font.setStrikeOut(completed)
        self.title_edit.setFont(font)
        self.style().unpolish(self)
        self.style().polish(self)
