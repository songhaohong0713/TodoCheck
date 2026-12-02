from __future__ import annotations

from datetime import date
from typing import Callable, Mapping

from PySide6.QtCore import QDate, QRect, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPalette
from PySide6.QtWidgets import (
    QCalendarWidget,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QTableView,
    QToolButton,
    QWidget,
)

from app import styles
from app.models import DayStatus


class CalendarView(QCalendarWidget):
    """Calendar with historical task status markers and no future selection."""

    date_selected = Signal(object)

    PAPER_COLOR = QColor(styles.PAPER)
    TEXT_COLOR = QColor(styles.TEXT)
    TODAY_FILL_COLOR = QColor(styles.PRIMARY)
    FUTURE_BORDER_COLOR = QColor(styles.FUTURE_BORDER)
    INCOMPLETE_COLOR = QColor(styles.BERRY)
    COMPLETE_COLOR = QColor(styles.LEAF)
    TODAY_OUTLINE_COLOR = QColor(styles.OUTLINE)
    TASK_PAPER_COLOR = QColor(styles.TASK_PAPER)
    MUTED_COLOR = QColor(styles.MUTED)
    OTHER_MONTH_TEXT_COLOR = QColor(styles.OTHER_MONTH_TEXT)

    def __init__(
        self,
        parent=None,
        *,
        today_provider: Callable[[], date] | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("calendarPage")
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.Base, self.TASK_PAPER_COLOR)
        palette.setColor(QPalette.ColorRole.AlternateBase, self.TASK_PAPER_COLOR)
        palette.setColor(
            QPalette.ColorGroup.Disabled,
            QPalette.ColorRole.Text,
            self.MUTED_COLOR,
        )
        self.setPalette(palette)
        self._today_provider = today_provider or date.today
        self._today = self._today_provider()
        self._month_statuses: dict[date, DayStatus] = {}
        self._month_label: QLabel | None = None
        self._other_month_dates: set[QDate] = set()
        # The weekday ribbon is drawn Monday-first (Chinese convention); pin the
        # grid to match instead of following the system locale, which starts
        # weeks on Sunday on many macOS setups and shifted every date a column.
        self.setFirstDayOfWeek(Qt.DayOfWeek.Monday)
        self.setHorizontalHeaderFormat(
            QCalendarWidget.HorizontalHeaderFormat.SingleLetterDayNames
        )
        self.setMaximumDate(self._to_qdate(self._today))
        self.clicked.connect(self._emit_date_selected)
        self.currentPageChanged.connect(self._update_next_month_navigation)
        self.currentPageChanged.connect(self._sync_month_label)
        self.currentPageChanged.connect(self._apply_other_month_formats)
        self._name_visual_surfaces()
        self._build_weekday_ribbon()
        self._build_legend()
        self._update_next_month_navigation(self.yearShown(), self.monthShown())
        self._apply_other_month_formats(self.yearShown(), self.monthShown())

    @property
    def month_statuses(self) -> dict[date, DayStatus]:
        return dict(self._month_statuses)

    @property
    def legend_entries(self) -> tuple[tuple[DayStatus, str], ...]:
        return (
            (DayStatus.INCOMPLETE, "有未完成任务"),
            (DayStatus.COMPLETE, "全部完成"),
        )

    @property
    def today_outline_color(self) -> QColor:
        return QColor(self.TODAY_OUTLINE_COLOR)

    def marker_color(self, status: DayStatus) -> QColor:
        if status is DayStatus.INCOMPLETE:
            return QColor(self.INCOMPLETE_COLOR)
        if status is DayStatus.COMPLETE:
            return QColor(self.COMPLETE_COLOR)
        return QColor()

    def is_date_enabled(self, value: date) -> bool:
        return value <= self._today

    def set_month_statuses(self, statuses: Mapping[date, DayStatus]) -> None:
        self._month_statuses = dict(statuses)
        self.updateCells()

    def refresh_today(self) -> None:
        """Refresh the live date boundary after the process crosses midnight."""
        self._today = self._today_provider()
        self.setMaximumDate(self._to_qdate(self._today))
        self._update_next_month_navigation(self.yearShown(), self.monthShown())
        self.updateCells()

    def paintCell(self, painter: QPainter, rect: QRect, value: QDate) -> None:
        """Draw each day as a small card matching the task rows."""
        painter.save()
        painter.fillRect(rect, self.PAPER_COLOR)
        font = QFont(self.font())
        if self._is_other_month(value):
            painter.setFont(font)
            painter.setPen(self.OTHER_MONTH_TEXT_COLOR)
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, str(value.day()))
            painter.restore()
            return

        day = date(value.year(), value.month(), value.day())
        enabled = self.is_date_enabled(day)
        is_today = day == self._today
        tile = rect.adjusted(2, 2, -2, -2)
        border = self.TODAY_OUTLINE_COLOR if enabled else self.FUTURE_BORDER_COLOR
        fill = self.TODAY_FILL_COLOR if is_today else self.TASK_PAPER_COLOR
        painter.fillRect(tile, border)
        painter.fillRect(tile.adjusted(2, 2, -2, -2), fill)

        color = self.marker_color(self._month_statuses.get(day, DayStatus.EMPTY))
        text_rect = tile.adjusted(0, 0, 0, -6) if color.isValid() else tile
        font.setBold(is_today)
        painter.setFont(font)
        painter.setPen(self.TEXT_COLOR if enabled else self.MUTED_COLOR)
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, str(value.day()))

        if color.isValid():
            marker_size = max(4, min(8, tile.width() // 5, tile.height() // 5))
            marker = QRect(
                tile.center().x() - marker_size // 2 + 1,
                tile.bottom() - marker_size - 3,
                marker_size,
                marker_size,
            )
            painter.fillRect(marker, color)
        painter.restore()

    def _is_other_month(self, value: QDate) -> bool:
        return (value.year(), value.month()) != (self.yearShown(), self.monthShown())

    def _emit_date_selected(self, value: QDate) -> None:
        day = date(value.year(), value.month(), value.day())
        if self.is_date_enabled(day):
            self.date_selected.emit(day)

    def _update_next_month_navigation(self, year: int, month: int) -> None:
        next_button = self.findChild(QToolButton, "qt_calendar_nextmonth")
        if next_button is not None:
            next_button.setEnabled((year, month) < (self._today.year, self._today.month))

    def _sync_month_label(self, year: int, month: int) -> None:
        if self._month_label is not None:
            self._month_label.setText(f"{year}年 {month}月")

    def _apply_other_month_formats(self, year: int, month: int) -> None:
        """Track the adjacent-month days shown in the 6-week grid.

        ``paintCell`` draws every cell itself, so no text formats are needed;
        the set only tells it which days to render as faint numbers.
        """
        first = QDate(year, month, 1)
        offset_into_week = (first.dayOfWeek() - self.firstDayOfWeek().value) % 7
        start = first.addDays(-(offset_into_week or 7))
        self._other_month_dates = {
            start.addDays(offset)
            for offset in range(42)
            if start.addDays(offset).month() != month
        }
        self.updateCells()

    def _configure_navigation(self, navigation: QWidget) -> None:
        previous_button = self.findChild(QToolButton, "qt_calendar_prevmonth")
        next_button = self.findChild(QToolButton, "qt_calendar_nextmonth")
        native_month = self.findChild(QToolButton, "qt_calendar_monthbutton")
        native_year = self.findChild(QToolButton, "qt_calendar_yearbutton")
        if previous_button is None or next_button is None:
            return

        previous_button.setIcon(QIcon())
        previous_button.setText("<")
        previous_button.setAccessibleName("上个月")
        next_button.setIcon(QIcon())
        next_button.setText(">")
        next_button.setAccessibleName("下个月")

        for native_control in (native_month, native_year):
            if native_control is not None:
                native_control.hide()

        layout = navigation.layout()
        if not isinstance(layout, QHBoxLayout):
            return
        for index in range(layout.count() - 2, 0, -1):
            layout.takeAt(index)

        month_label = QLabel(navigation, objectName="calendarMonthLabel")
        month_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        month_label.setAccessibleName("当前月份")
        layout.insertWidget(1, month_label, 1)
        self._month_label = month_label
        self._sync_month_label(self.yearShown(), self.monthShown())

    def _build_legend(self) -> None:
        legend = QWidget(self, objectName="calendarLegend")
        layout = QHBoxLayout(legend)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(5)
        for status, copy in self.legend_entries:
            marker = QLabel()
            marker.setFixedSize(8, 8)
            marker.setStyleSheet(f"background: {self.marker_color(status).name()};")
            layout.addWidget(marker)
            layout.addWidget(QLabel(copy))
            layout.addSpacing(8)
        layout.addStretch()
        calendar_layout = self.layout()
        if calendar_layout is not None:
            calendar_layout.addWidget(legend)

    def _build_weekday_ribbon(self) -> None:
        ribbon = QWidget(self, objectName="calendarWeekdayRibbon")
        layout = QHBoxLayout(ribbon)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        for copy in ("一", "二", "三", "四", "五", "六", "日"):
            label = QLabel(copy, ribbon, objectName="calendarWeekdayLabel")
            label.setFont(QFont(self.font().family()))
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(label, 1)

        calendar_layout = self.layout()
        if calendar_layout is not None:
            calendar_layout.insertWidget(1, ribbon)

    def _name_visual_surfaces(self) -> None:
        navigation = self.findChild(QWidget, "qt_calendar_navigationbar")
        if navigation is not None:
            navigation.setObjectName("calendarNavigation")
            self._configure_navigation(navigation)

        table = self.findChild(QTableView, "qt_calendar_calendarview")
        if table is not None:
            table.setObjectName("calendarTable")
            table.viewport().setObjectName("calendarViewport")
            table.setColumnHidden(0, True)
            table.setRowHidden(0, True)
            table.setShowGrid(False)
            header = table.horizontalHeader()
            if isinstance(header, QHeaderView):
                header.setObjectName("calendarHeader")

    @staticmethod
    def _to_qdate(value: date) -> QDate:
        return QDate(value.year, value.month, value.day)
