from datetime import date

import pytest
from PySide6.QtCore import QDate, QLocale, Qt
from PySide6.QtWidgets import QCalendarWidget, QTableView

from app.calendar_view import CalendarView


@pytest.fixture
def sunday_first_locale():
    """Reproduce macOS setups whose locale starts the week on Sunday."""
    previous = QLocale()
    QLocale.setDefault(QLocale(QLocale.Language.English, QLocale.Country.UnitedStates))
    yield
    QLocale.setDefault(previous)


def _first_row(calendar):
    table = calendar.findChild(QTableView)
    model = table.model()
    columns = [c for c in range(model.columnCount()) if not table.isColumnHidden(c)]
    return [model.index(1, c).data(Qt.ItemDataRole.DisplayRole) for c in columns]


def test_system_locale_would_start_on_sunday(qapp, sunday_first_locale):
    assert QCalendarWidget().firstDayOfWeek() == Qt.DayOfWeek.Sunday


def test_grid_is_monday_first_regardless_of_locale(qapp, sunday_first_locale):
    calendar = CalendarView(today_provider=lambda: date(2026, 12, 2))
    calendar.setCurrentPage(2026, 12)
    assert calendar.firstDayOfWeek() == Qt.DayOfWeek.Monday
    # 2026-12-01 is a Tuesday: Monday-first grid starts on Mon 30 Nov.
    assert _first_row(calendar) == [30, 1, 2, 3, 4, 5, 6]


def test_adjacent_month_days_are_detected_from_the_shown_month(qapp, sunday_first_locale):
    calendar = CalendarView(today_provider=lambda: date(2026, 12, 2))
    calendar.setCurrentPage(2026, 12)
    assert calendar._is_other_month(QDate(2026, 11, 30))
    assert calendar._is_other_month(QDate(2027, 1, 1))
    assert not calendar._is_other_month(QDate(2026, 12, 1))
    assert QDate(2026, 11, 30) in calendar._other_month_dates
    assert QDate(2026, 11, 29) not in calendar._other_month_dates
