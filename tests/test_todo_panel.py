from datetime import date, datetime

import pytest

from app.todo_panel import TodoPanel

TODAY = date(2026, 12, 1)


@pytest.fixture
def panel(qapp, db):
    widget = TodoPanel(
        db,
        today_provider=lambda: TODAY,
        now_provider=lambda: datetime(2026, 12, 1, 9, 0),
        error_notifier=lambda message: None,
    )
    yield widget
    widget.close()
    widget.deleteLater()


def test_list_refresh_skips_calendar_query(panel, db, monkeypatch):
    calls = []
    original = db.month_statuses
    monkeypatch.setattr(db, "month_statuses", lambda *a: calls.append(a) or original(*a))
    panel.refresh()
    assert calls == []
    panel.show_calendar()
    assert calls


def test_calendar_page_has_its_own_heading(panel):
    panel.show_calendar()
    assert panel.heading.text() == "任务日历"
    panel.toggle_calendar()
    assert panel.heading.text() == "今日任务"
