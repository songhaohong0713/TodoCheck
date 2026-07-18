from __future__ import annotations

from datetime import date
from typing import Callable, Mapping

from PySide6.QtCore import QDate, QIdentityProxyModel, QModelIndex, QRect, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QCalendarWidget,
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QTableView,
    QToolButton,
    QWidget,
)

from app.models import DayStatus


class WeekdayHeaderProxy(QIdentityProxyModel):
    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and index.row() == 0 and index.column() > 0:
            value = super().data(index, role)
            if isinstance(value, str) and value.startswith("周"):
                return value[1:]
        return super().data(index, role)


class CalendarView(QCalendarWidget):
    """Calendar with historical task status markers and no future selection."""

    date_selected = Signal(object)

    INCOMPLETE_COLOR = QColor("#c33b32")
    COMPLETE_COLOR = QColor("#4f8f3a")
    TODAY_OUTLINE_COLOR = QColor("#7b4a2b")
    TASK_PAPER_COLOR = QColor("#FFE39A")
    MUTED_COLOR = QColor("#9A7747")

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
        self._weekday_header_proxy: WeekdayHeaderProxy | None = None
        self._month_label: QLabel | None = None
        self.setMaximumDate(self._to_qdate(self._today))
        self.clicked.connect(self._emit_date_selected)
        self.currentPageChanged.connect(self._update_next_month_navigation)
        self.currentPageChanged.connect(self._sync_month_label)
        self._name_visual_surfaces()
        self._build_legend()
        self._update_next_month_navigation(self.yearShown(), self.monthShown())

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
        super().paintCell(painter, rect, value)
        day = date(value.year(), value.month(), value.day())
        painter.save()
        if day == self._today:
            painter.setPen(QPen(self.TODAY_OUTLINE_COLOR, 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(rect.adjusted(1, 1, -2, -2))

        color = self.marker_color(self._month_statuses.get(day, DayStatus.EMPTY))
        if color.isValid():
            marker_size = max(3, min(6, rect.width() // 5, rect.height() // 5))
            marker = QRect(
                rect.right() - marker_size - 2,
                rect.bottom() - marker_size - 2,
                marker_size,
                marker_size,
            )
            painter.fillRect(marker, color)
        painter.restore()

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
            marker = QLabel("■")
            marker.setStyleSheet(f"color: {self.marker_color(status).name()};")
            layout.addWidget(marker)
            layout.addWidget(QLabel(copy))
            layout.addSpacing(8)
        layout.addStretch()
        calendar_layout = self.layout()
        if calendar_layout is not None:
            calendar_layout.addWidget(legend)

    def _name_visual_surfaces(self) -> None:
        navigation = self.findChild(QWidget, "qt_calendar_navigationbar")
        if navigation is not None:
            navigation.setObjectName("calendarNavigation")
            self._configure_navigation(navigation)

        table = self.findChild(QTableView, "qt_calendar_calendarview")
        if table is not None:
            table.setObjectName("calendarTable")
            table.viewport().setObjectName("calendarViewport")
            self._install_weekday_header_proxy(table)
            table.setColumnHidden(0, True)
            table.setShowGrid(True)
            header = table.horizontalHeader()
            if isinstance(header, QHeaderView):
                header.setObjectName("calendarHeader")

    def _install_weekday_header_proxy(self, table: QTableView) -> None:
        source_model = table.model()
        if source_model is None or isinstance(source_model, WeekdayHeaderProxy):
            return
        proxy = WeekdayHeaderProxy(self)
        proxy.setSourceModel(source_model)
        table.setModel(proxy)
        self._weekday_header_proxy = proxy

    @staticmethod
    def _to_qdate(value: date) -> QDate:
        return QDate(value.year, value.month, value.day)
