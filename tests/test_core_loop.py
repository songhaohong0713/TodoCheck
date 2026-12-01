"""Today-first behaviour: carry-over tasks, abandon, and pet attention."""

from datetime import date, datetime, timedelta

import pytest

from app.controller import AppController
from app.models import DayStatus
from app.settings import SettingsStore
from app.startup import UnsupportedStartupManager
from app.task_service import TaskService

TODAY = date(2026, 12, 1)
NOW = datetime(2026, 12, 1, 9, 0)
LAST_WEEK = TODAY - timedelta(days=7)


@pytest.fixture
def controller(qapp, db, tmp_path):
    instance = AppController(
        qapp,
        database=db,
        settings_store=SettingsStore(tmp_path / "settings.json"),
        today_provider=lambda: TODAY,
        now_provider=lambda: NOW,
        startup_manager=UnsupportedStartupManager(),
        log_dir=tmp_path / "logs",
    )
    yield instance
    instance.midnight_timer.stop()
    instance.celebrate_timer.stop()
    instance.panel.undo_timer.stop()
    qapp.removeEventFilter(instance)
    instance.panel.close()
    instance.pet.close()
    instance.tray.hide()
    instance.deleteLater()


def _row(panel, todo_id):
    return next(row for row in panel.task_rows() if row.todo_id == todo_id)


# --- database ---------------------------------------------------------------

def test_dashboard_keeps_carry_over_tasks_completed_today(db):
    open_old = db.add("还没做", LAST_WEEK)
    done_today = db.add("今天补完", LAST_WEEK)
    done_before = db.add("早就做完", LAST_WEEK)
    db.set_completed(done_today, True, now=NOW)
    db.set_completed(done_before, True, now=datetime(2026, 11, 25, 10, 0))
    titles = [todo.title for todo in db.list_dashboard(TODAY)]
    assert titles == ["还没做", "今天补完"]
    assert open_old


def test_abandoned_tasks_leave_dashboard_but_stay_in_history(db):
    todo_id = db.add("不做了", LAST_WEEK)
    db.abandon(todo_id, now=NOW)
    assert db.list_dashboard(TODAY) == []
    [kept] = db.list_for_date(LAST_WEEK)
    assert kept.abandoned
    assert db.month_statuses(LAST_WEEK.year, LAST_WEEK.month) == {}
    db.unabandon(todo_id)
    assert [todo.id for todo in db.list_dashboard(TODAY)] == [todo_id]


def test_has_unfinished_on_only_looks_at_that_day(db):
    db.add("旧任务", LAST_WEEK)
    assert not db.has_unfinished_on(TODAY)
    today_id = db.add("今天的", TODAY)
    assert db.has_unfinished_on(TODAY)
    db.set_completed(today_id, True, now=NOW)
    assert not db.has_unfinished_on(TODAY)


def test_postpone_clears_abandoned(db):
    todo_id = db.add("捡回来", LAST_WEEK)
    db.abandon(todo_id, now=NOW)
    db.postpone(todo_id, TODAY)
    [todo] = db.list_for_date(TODAY)
    assert not todo.abandoned and not todo.completed


def test_task_service_matches_database_rules(db):
    db.add("旧未完成", LAST_WEEK)
    finished = db.add("旧今天完成", LAST_WEEK)
    db.set_completed(finished, True, now=NOW)
    db.add("今天", TODAY)
    groups = TaskService.group_dashboard(db.list_dashboard(TODAY), TODAY)
    assert [t.title for t in groups.historical_unfinished] == ["旧未完成", "旧今天完成"]
    assert [t.title for t in groups.today_created] == ["今天"]
    assert TaskService.day_status(list(groups.today_created)) is DayStatus.INCOMPLETE


# --- panel ------------------------------------------------------------------

def test_completing_a_carry_over_task_keeps_it_visible(controller, db):
    todo_id = db.add("上周的事", LAST_WEEK)
    controller.panel.show_today()
    _row(controller.panel, todo_id).checkbox.setChecked(True)
    row = _row(controller.panel, todo_id)
    assert row.checkbox.isChecked()
    assert controller.panel.visible_titles("historical_unfinished") == ["上周的事"]


def test_carry_over_rows_offer_move_and_abandon(controller, db):
    old_id = db.add("旧的", LAST_WEEK)
    new_id = db.add("新的", TODAY)
    controller.panel.show_today()
    old_row, new_row = _row(controller.panel, old_id), _row(controller.panel, new_id)
    assert old_row.is_carry_over and not new_row.is_carry_over
    assert not old_row.move_today_button.isHidden()
    assert not old_row.abandon_button.isHidden()
    assert old_row.edit_button.isHidden()
    assert new_row.move_today_button.isHidden() and new_row.abandon_button.isHidden()


def test_move_to_today(controller, db):
    todo_id = db.add("挪过来", LAST_WEEK)
    controller.panel.show_today()
    _row(controller.panel, todo_id).move_today_button.click()
    assert controller.panel.visible_titles("historical_unfinished") == []
    assert controller.panel.visible_titles("today_created") == ["挪过来"]
    assert controller.pet.attention_visible


def test_abandon_can_be_undone(controller, db):
    todo_id = db.add("算了", LAST_WEEK)
    controller.panel.show_today()
    _row(controller.panel, todo_id).abandon_button.click()
    assert controller.panel.visible_titles("historical_unfinished") == []
    assert controller.panel.undo_label.text() == "任务已放弃"
    assert not controller.panel.undo_bar.isHidden()
    controller.panel.undo_delete()
    assert controller.panel.visible_titles("historical_unfinished") == ["算了"]


def test_abandon_after_delete_commits_the_delete(controller, db):
    deleted = db.add("删", TODAY)
    abandoned = db.add("弃", LAST_WEEK)
    controller.panel.show_today()
    controller.panel._delete(deleted)
    controller.panel._abandon(abandoned)
    with db._connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM todos WHERE id = ?", (deleted,)).fetchone()[0] == 0
    controller.panel.undo_delete()
    assert controller.panel.visible_titles("historical_unfinished") == ["弃"]


def test_abandoned_task_is_shown_muted_in_its_day(controller, db):
    todo_id = db.add("放弃的", LAST_WEEK)
    db.abandon(todo_id, now=NOW)
    controller.panel.show_date(LAST_WEEK)
    row = _row(controller.panel, todo_id)
    assert row.property("abandoned") is True
    assert row.title_label.font().strikeOut()


# --- pet --------------------------------------------------------------------

def test_old_tasks_alone_do_not_keep_the_red_dot_on(controller, db):
    db.add("陈年旧事", LAST_WEEK)
    controller.start()
    assert not controller.pet.attention_visible
    assert controller.pet.state == "idle"


def test_finishing_todays_last_task_celebrates_despite_old_backlog(controller, db):
    db.add("陈年旧事", LAST_WEEK)
    today_id = db.add("今天的", TODAY)
    controller.start()
    assert controller.pet.attention_visible
    controller.panel.show_today()
    _row(controller.panel, today_id).checkbox.setChecked(True)
    assert controller.pet.state == "celebrate"
    assert not controller.pet.attention_visible


def test_completing_old_task_does_not_celebrate(controller, db):
    old_id = db.add("旧", LAST_WEEK)
    db.add("今天还没做", TODAY)
    controller.start()
    controller.panel.show_today()
    _row(controller.panel, old_id).checkbox.setChecked(True)
    assert controller.pet.state == "attention"
