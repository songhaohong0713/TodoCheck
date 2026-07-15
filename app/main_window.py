from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QDate, QPoint, QSize, Qt
from PySide6.QtGui import QAction, QFont, QIcon, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCalendarWidget,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.database import Todo, TodoDatabase


class MainWindow(QMainWindow):
    TODO_ID_ROLE = Qt.ItemDataRole.UserRole
    PLAN_DATE_ROLE = Qt.ItemDataRole.UserRole + 1

    def __init__(
        self,
        database: TodoDatabase | None = None,
        today_provider: Callable[[], date] | None = None,
    ) -> None:
        super().__init__()
        self.database = database or TodoDatabase()
        self._today_provider = today_provider or date.today
        self.today = self._today_provider()
        self.selected_date = self.today

        self.resource_dir = Path(__file__).resolve().parent / "resources"
        self.setWindowIcon(QIcon(str(self.resource_dir / "chick.ico")))

        self.setWindowTitle("牧场任务簿")
        self.resize(700, 620)
        self.setMinimumSize(520, 420)
        self._build_ui()
        self._apply_style()
        self.refresh()

    def _build_ui(self) -> None:
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(16)

        header_row = QHBoxLayout()
        self.mascot = QLabel()
        self.mascot.setObjectName("mascot")
        mascot_pixmap = QPixmap(str(self.resource_dir / "chick.png"))
        self.mascot.setPixmap(
            mascot_pixmap.scaled(
                72,
                72,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.FastTransformation,
            )
        )
        self.mascot.setFixedSize(78, 78)
        self.mascot.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mascot.setToolTip("打开日历")
        self.mascot.mousePressEvent = self.show_calendar
        header_row.addWidget(self.mascot)

        heading = QLabel("今日任务")
        self.heading = heading
        heading.setObjectName("heading")
        heading.setFont(self._pixel_font(22, QFont.Weight.Bold))
        header_row.addWidget(heading)
        header_row.addStretch()
        layout.addLayout(header_row)

        self.summary_label = QLabel()
        self.summary_label.setObjectName("summary")
        layout.addWidget(self.summary_label)

        add_row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setFont(self._pixel_font(13))
        self.input.setPlaceholderText("输入任务后按 Enter…")
        self.input.setClearButtonEnabled(True)
        self.input.returnPressed.connect(self.add_todo)
        add_row.addWidget(self.input, 1)

        add_button = QPushButton("添加")
        add_button.setObjectName("primaryButton")
        add_button.clicked.connect(self.add_todo)
        add_row.addWidget(add_button)
        layout.addLayout(add_row)

        self.todo_list = QListWidget()
        self.todo_list.setFont(self._pixel_font(14, QFont.Weight.Bold))
        self.todo_list.setAlternatingRowColors(True)
        self.todo_list.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.todo_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.todo_list.customContextMenuRequested.connect(self.show_context_menu)
        self.todo_list.itemChanged.connect(self.on_item_changed)
        layout.addWidget(self.todo_list, 1)

        hint = QLabel("双击文字可编辑；右键可以删除任务")
        hint.setObjectName("hint")
        layout.addWidget(hint)

        self.setCentralWidget(root)

    def refresh(self) -> None:
        self._sync_today()
        if self.selected_date == self.today:
            todos = self.database.list_for_today_dashboard(self.today)
        else:
            todos = self.database.list_for_date(self.selected_date)
        self.todo_list.blockSignals(True)
        self.todo_list.clear()
        for todo in todos:
            self.todo_list.addItem(self._make_item(todo))
        self.todo_list.blockSignals(False)

        completed = sum(todo.completed for todo in todos)
        overdue = sum(todo.plan_date < self.today.isoformat() for todo in todos)
        summary = f"{self.selected_date:%Y-%m-%d}  ·  已完成 {completed}/{len(todos)}"
        if self.selected_date == self.today and overdue:
            summary += f"  ·  历史未完成 {overdue}"
        self.summary_label.setText(summary)
        self.heading.setText("今日任务" if self.selected_date == self.today else "往日任务")

    def _make_item(self, todo: Todo) -> QListWidgetItem:
        overdue = self.selected_date == self.today and todo.plan_date < self.today.isoformat()
        display_title = todo.title
        if overdue:
            task_date = date.fromisoformat(todo.plan_date)
            display_title = f"〔逾期 {task_date:%m/%d}〕{todo.title}"
        item = QListWidgetItem(display_title)
        item.setFont(self._pixel_font(14, QFont.Weight.Bold))
        item.setSizeHint(QSize(0, 58))
        item.setData(self.TODO_ID_ROLE, todo.id)
        item.setData(self.PLAN_DATE_ROLE, todo.plan_date)
        item.setFlags(
            item.flags()
            | Qt.ItemFlag.ItemIsUserCheckable
            | Qt.ItemFlag.ItemIsEditable
        )
        item.setCheckState(
            Qt.CheckState.Checked if todo.completed else Qt.CheckState.Unchecked
        )
        if todo.completed:
            font = item.font()
            font.setStrikeOut(True)
            item.setFont(font)
            item.setForeground(Qt.GlobalColor.gray)
        return item

    @staticmethod
    def _pixel_font(size: int, weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
        font = QFont("SimSun", size, weight)
        font.setStyleStrategy(QFont.StyleStrategy.NoAntialias)
        font.setHintingPreference(QFont.HintingPreference.PreferFullHinting)
        return font

    def add_todo(self) -> None:
        self._sync_today()
        title = self.input.text().strip()
        if not title:
            return
        self.database.add(title, self.selected_date)
        self.input.clear()
        self.refresh()
        self.input.setFocus()

    def on_item_changed(self, item: QListWidgetItem) -> None:
        todo_id = int(item.data(self.TODO_ID_ROLE))
        title = item.text().strip()
        if title.startswith("〔逾期 ") and "〕" in title:
            title = title.split("〕", 1)[1].strip()
        if not title:
            QMessageBox.information(self, "无法保存", "任务标题不能为空。")
            self.refresh()
            return
        self.database.update_title(todo_id, title)
        completed = item.checkState() == Qt.CheckState.Checked
        self.database.set_completed(todo_id, completed)
        self.refresh()

    def show_context_menu(self, position) -> None:
        item = self.todo_list.itemAt(position)
        if item is None:
            return

        menu = QMenu(self)
        if self.selected_date <= self.today:
            postpone_action = QAction("延期到明天", self)
            postpone_action.triggered.connect(lambda: self.postpone_item(item))
            menu.addAction(postpone_action)
            menu.addSeparator()
        delete_action = QAction("删除任务", self)
        delete_action.triggered.connect(lambda: self.delete_item(item))
        menu.addAction(delete_action)
        menu.exec(self.todo_list.mapToGlobal(position))

    def delete_item(self, item: QListWidgetItem) -> None:
        answer = QMessageBox.question(
            self,
            "删除任务",
            f"确定删除“{item.text()}”吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer == QMessageBox.StandardButton.Yes:
            self.database.delete(int(item.data(self.TODO_ID_ROLE)))
            self.refresh()

    def postpone_item(self, item: QListWidgetItem) -> None:
        self._sync_today()
        target_date = max(self.selected_date, self.today) + timedelta(days=1)
        self.database.postpone(int(item.data(self.TODO_ID_ROLE)), target_date)
        self.refresh()
        self.statusBar().showMessage(f"任务已延期到 {target_date:%Y-%m-%d}", 3000)

    def select_calendar_date(self, value: QDate) -> None:
        self.selected_date = date(value.year(), value.month(), value.day())
        self.calendar.close()
        self.refresh()

    def show_calendar(self, event=None) -> None:
        self.calendar = QCalendarWidget(self)
        self.calendar.setWindowFlags(Qt.WindowType.Popup)
        self.calendar.setSelectedDate(
            QDate(self.selected_date.year, self.selected_date.month, self.selected_date.day)
        )
        self.calendar.clicked.connect(self.select_calendar_date)
        position = self.mascot.mapToGlobal(QPoint(0, self.mascot.height()))
        self.calendar.move(position)
        self.calendar.show()

    def _sync_today(self) -> None:
        current_today = self._today_provider()
        if current_today == self.today:
            return
        was_showing_today = self.selected_date == self.today
        self.today = current_today
        if was_showing_today:
            self.selected_date = current_today

    def _apply_style(self) -> None:
        self.setStyleSheet(
            """
            QMainWindow, QWidget {
                background: #f3d99b;
                color: #4a2818;
                font-family: "Microsoft YaHei", "SimHei";
            }
            QLabel#heading { color: #6f321b; }
            QLabel#mascot { background: transparent; }
            QLabel#summary { color: #7a4a27; font-size: 14px; font-weight: 600; }
            QLabel#hint { color: #8d6542; font-size: 12px; }
            QLineEdit {
                background: #fff3c7;
                border: 3px solid #8b4b24;
                border-radius: 0px;
                padding: 10px 12px;
                font-size: 14px;
                font-family: "SimSun";
            }
            QLineEdit:focus { border-color: #c8782f; background: #fff8dc; }
            QPushButton {
                background: #d99a45;
                color: #4a2818;
                border: 3px solid #75401f;
                border-radius: 0px;
                padding: 7px 12px;
                font-weight: 700;
                font-family: "SimSun";
            }
            QPushButton:hover { background: #efb85e; }
            QPushButton:pressed { background: #c27c32; padding-top: 9px; }
            QPushButton#primaryButton {
                background: #6e9f3d;
                color: #fff6cf;
                border-color: #3f6528;
                padding: 11px 22px;
            }
            QPushButton#primaryButton:hover { background: #83b94d; }
            QListWidget {
                background: transparent;
                border: none;
                padding: 2px;
                outline: none;
                font-size: 15px;
                font-family: "SimSun";
            }
            QListWidget::item {
                background: #ffd98a;
                color: #542513;
                border: 3px solid #7b3518;
                border-top-color: #a95320;
                border-left-color: #a95320;
                padding: 12px 10px;
                margin: 4px 2px;
            }
            QListWidget::item:selected {
                background: #ffe7a9;
                color: #542513;
                border-color: #d17a28;
            }
            QListWidget::item:checked { background: #d9c486; color: #765b38; }
            QListWidget::indicator {
                width: 18px;
                height: 18px;
                border: 2px solid #7b3518;
                background: #fff1bd;
            }
            QListWidget::indicator:checked {
                background: #6e9f3d;
                border: 3px solid #3f6528;
            }
            QMenu, QCalendarWidget { background: #fff3c7; color: #4a2818; }
            QMenu::item:selected { background: #f4c96f; }
            QStatusBar { background: #75401f; color: #fff3c7; }
            """
        )
