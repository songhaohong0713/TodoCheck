from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QWidget,
)

from app.models import Todo
from app import styles
from app.styles import ui_icon


class ClickableLabel(QLabel):
    clicked = Signal()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mouseReleaseEvent(event)


class PixelCheckBox(QAbstractButton):
    """A 16 px pixel-art checkbox drawn identically on every platform.

    The native QCheckBox indicator is offset differently by each style
    (macOS draws it past its fixed size and into the title), so the box is
    painted by hand on a 2 px grid, with a pixel tick when checked.
    """

    SIZE = 16
    PIXEL = 2
    # Tick cells on the 8x8 (2 px) grid.
    TICK = ((1, 4), (2, 5), (3, 6), (4, 5), (5, 4), (6, 3), (6, 2))

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(self.SIZE, self.SIZE)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt API
        return QSize(self.SIZE, self.SIZE)

    def enterEvent(self, event) -> None:  # noqa: N802 - Qt API
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802 - Qt API
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        del event
        p = self.PIXEL
        checked = self.isChecked()
        enabled = self.isEnabled()
        if not enabled:
            border, fill = styles.MUTED, styles.TASK_PAPER
        elif checked:
            border, fill = styles.LEAF_DARK, styles.LEAF
        else:
            border = styles.PRIMARY_PRESSED if self.hasFocus() else styles.OUTLINE
            fill = styles.PRIMARY_HOVER if self.underMouse() else styles.EDITOR_PAPER
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(border))
        painter.fillRect(self.rect().adjusted(p, p, -p, -p), QColor(fill))
        if checked:
            tick = QColor(styles.EDITOR_PAPER if enabled else styles.MUTED)
            for x, y in self.TICK:
                painter.fillRect(x * p, y * p, p, p, tick)


class TaskRow(QWidget):
    completion_changed = Signal(int, bool)
    title_changed = Signal(int, str)
    delete_requested = Signal(int)
    move_to_today_requested = Signal(int)

    def __init__(
        self,
        todo: Todo,
        *,
        read_only: bool = False,
        historical: bool = False,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.todo_id = todo.id
        self.is_read_only = read_only
        # Open tasks carried over from an earlier day get "move to today"
        # instead of the plain edit button (clicking the title still edits).
        self.is_carry_over = historical and not read_only and not todo.completed
        self._editing = False
        self._saved_title = todo.title
        self._hovered = False
        self.setObjectName("taskRow")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setMinimumHeight(30)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(7, 4, 5, 4)
        layout.setSpacing(6)

        self.checkbox = PixelCheckBox()
        self.checkbox.setObjectName("taskCheckbox")
        self.checkbox.setChecked(todo.completed)
        self.checkbox.setEnabled(not read_only)
        self._update_checkbox_accessibility(todo.completed)
        layout.addWidget(self.checkbox)

        self.title_label = ClickableLabel(todo.title)
        self.title_label.setObjectName("taskTitle")
        self.title_label.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        layout.addWidget(self.title_label, 1)

        self.title_edit = QLineEdit(todo.title)
        self.title_edit.setObjectName("taskTitleEditor")
        self.title_edit.setFrame(False)
        self.title_edit.hide()
        layout.addWidget(self.title_edit, 1)

        self.row_actions = QWidget(objectName="rowActions")
        actions_layout = QHBoxLayout(self.row_actions)
        actions_layout.setContentsMargins(0, 0, 0, 0)
        actions_layout.setSpacing(2)
        self.edit_button = self._action_button("pencil", "editButton", "编辑任务")
        self.move_today_button = QPushButton("移到今天")
        self.move_today_button.setObjectName("moveTodayButton")
        self.move_today_button.setAccessibleName("移到今天")
        self.move_today_button.setFixedHeight(22)
        self.delete_button = self._action_button("cross", "deleteButton", "删除任务")
        actions_layout.addWidget(self.edit_button)
        actions_layout.addWidget(self.move_today_button)
        actions_layout.addWidget(self.delete_button)
        self.edit_button.setVisible(not self.is_carry_over)
        self.move_today_button.setVisible(self.is_carry_over)
        layout.addWidget(self.row_actions)

        for child in (
            self.checkbox,
            self.title_label,
            self.title_edit,
            self.edit_button,
            self.move_today_button,
            self.delete_button,
        ):
            child.installEventFilter(self)

        self.checkbox.toggled.connect(self._completion_toggled)
        self.title_label.clicked.connect(self.begin_edit)
        self.title_edit.returnPressed.connect(self.save_edit)
        self.title_edit.editingFinished.connect(self._editing_finished)
        self.edit_button.clicked.connect(self.begin_edit)
        self.delete_button.clicked.connect(self.request_delete)
        self.move_today_button.clicked.connect(self.request_move_to_today)
        self._set_completed_style(todo.completed)
        self._update_action_visibility()

    def _action_button(self, icon: str, name: str, accessible_name: str) -> QPushButton:
        button = QPushButton()
        button.setIcon(ui_icon(icon))
        button.setIconSize(QSize(16, 16))
        button.setObjectName(name)
        button.setAccessibleName(accessible_name)
        button.setToolTip(accessible_name)
        button.setFixedSize(22, 22)
        return button

    @property
    def title(self) -> str:
        return self._saved_title

    @property
    def is_editing(self) -> bool:
        return self._editing

    def set_editing(self, editing: bool) -> None:
        if editing:
            self.begin_edit()
        else:
            self.cancel_edit()

    def begin_edit(self) -> None:
        if self.is_read_only or self._editing:
            return
        self._editing = True
        self.title_edit.setText(self._saved_title)
        self.title_label.hide()
        self.title_edit.show()
        self._update_action_visibility()
        self.title_edit.setFocus()
        self.title_edit.selectAll()

    def cancel_edit(self) -> None:
        if not self._editing:
            return
        self.title_edit.setText(self._saved_title)
        self._finish_edit_display()

    def save_edit(self) -> None:
        if not self._editing:
            return
        title = self.title_edit.text().strip()
        if not title:
            self.cancel_edit()
            return
        changed = title != self._saved_title
        self._saved_title = title
        self.title_label.setText(title)
        self.title_edit.setText(title)
        self._finish_edit_display()
        if changed:
            self.title_changed.emit(self.todo_id, title)

    def _finish_edit_display(self) -> None:
        self._editing = False
        self.title_edit.hide()
        self.title_label.show()
        self._update_action_visibility()

    def set_completed(self, completed: bool) -> None:
        self.checkbox.setChecked(completed)

    def set_title(self, title: str) -> None:
        title = title.strip()
        if not title:
            return
        self._saved_title = title
        self.title_label.setText(title)
        self.title_edit.setText(title)
        if not self.is_read_only:
            self.title_changed.emit(self.todo_id, title)

    def request_delete(self) -> None:
        if not self.is_read_only:
            self.delete_requested.emit(self.todo_id)

    def request_move_to_today(self) -> None:
        if self.is_carry_over:
            self.move_to_today_requested.emit(self.todo_id)

    def enterEvent(self, event) -> None:
        self._hovered = True
        self._update_action_visibility()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        self._hovered = False
        self._update_action_visibility()
        super().leaveEvent(event)

    def focusInEvent(self, event) -> None:
        self._update_action_visibility()
        super().focusInEvent(event)

    def focusOutEvent(self, event) -> None:
        super().focusOutEvent(event)
        QTimer.singleShot(0, self._update_action_visibility)

    def eventFilter(self, watched, event) -> bool:
        if watched is self.title_edit and event.type() == QEvent.Type.KeyPress:
            if event.key() == Qt.Key.Key_Escape:
                self.cancel_edit()
                self.setFocus()
                return True
        if event.type() in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
            QTimer.singleShot(0, self._update_action_visibility)
        return super().eventFilter(watched, event)

    def _editing_finished(self) -> None:
        if self._editing:
            self.save_edit()

    def _update_action_visibility(self) -> None:
        visible = not self.is_read_only and (
            self._editing
            or self._hovered
            or self.hasFocus()
            or self.isAncestorOf(QApplication.focusWidget())
        )
        self.row_actions.setVisible(visible)

    def _completion_toggled(self, completed: bool) -> None:
        self._update_checkbox_accessibility(completed)
        self._set_completed_style(completed)
        if not self.is_read_only:
            self.completion_changed.emit(self.todo_id, completed)

    def _update_checkbox_accessibility(self, completed: bool) -> None:
        state = "已完成" if completed else "未完成"
        self.checkbox.setAccessibleName(f"任务复选框：{state}")
        self.checkbox.setAccessibleDescription(f"当前任务状态为{state}")

    def _set_completed_style(self, completed: bool) -> None:
        self.setProperty("completed", completed)
        font = self.title_label.font()
        font.setStrikeOut(completed)
        self.title_label.setFont(font)
        self.style().unpolish(self)
        self.style().polish(self)
