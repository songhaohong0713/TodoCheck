"""Today-first behaviour: carry-over tasks and pet attention."""

from datetime import date, datetime, timedelta

import pytest

from app.controller import AppController
from app.models import DayStatus
from app.settings import SettingsStore
from app.startup import UnsupportedStartupManager
from app.task_service import TaskService

TODAY = date(2026, 12, 1)


def _onboarded_store(tmp_path):
    """Settings for a returning user, so onboarding does not open the panel."""
    path = tmp_path / "settings.json"
    path.write_text('{"onboarding_done": true}', encoding="utf-8")
    return SettingsStore(path)
NOW = datetime(2026, 12, 1, 9, 0)
LAST_WEEK = TODAY - timedelta(days=7)


@pytest.fixture
def controller(qapp, db, tmp_path):
    instance = AppController(
        qapp,
        database=db,
        settings_store=_onboarded_store(tmp_path),
        today_provider=lambda: TODAY,
        now_provider=lambda: NOW,
        startup_manager=UnsupportedStartupManager(),
        log_dir=tmp_path / "logs",
    )
    yield instance
    instance.midnight_timer.stop()
    instance.day_check_timer.stop()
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


def test_has_unfinished_on_only_looks_at_that_day(db):
    db.add("旧任务", LAST_WEEK)
    assert not db.has_unfinished_on(TODAY)
    today_id = db.add("今天的", TODAY)
    assert db.has_unfinished_on(TODAY)
    db.set_completed(today_id, True, now=NOW)
    assert not db.has_unfinished_on(TODAY)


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


def test_carry_over_rows_offer_move_to_today(controller, db):
    old_id = db.add("旧的", LAST_WEEK)
    new_id = db.add("新的", TODAY)
    controller.panel.show_today()
    old_row, new_row = _row(controller.panel, old_id), _row(controller.panel, new_id)
    assert old_row.is_carry_over and not new_row.is_carry_over
    assert not old_row.move_today_button.isHidden()
    assert old_row.move_today_button.text() == "移到今天"
    assert old_row.edit_button.isHidden()
    assert new_row.move_today_button.isHidden()
    assert not new_row.edit_button.isHidden()


def test_move_to_today_reopens_a_task_completed_earlier(db):
    todo_id = db.add("重新做", LAST_WEEK)
    db.set_completed(todo_id, True, now=datetime(2026, 11, 25, 10, 0))
    db.postpone(todo_id, TODAY)
    [todo] = db.list_for_date(TODAY)
    assert todo.id == todo_id and not todo.completed and todo.completed_at is None


def test_delete_from_history_can_be_undone(controller, db):
    todo_id = db.add("删掉的旧任务", LAST_WEEK)
    controller.panel.show_today()
    _row(controller.panel, todo_id).delete_button.click()
    assert controller.panel.visible_titles("historical_unfinished") == []
    assert controller.panel.undo_label.text() == "任务已删除"
    controller.panel.undo_delete()
    assert controller.panel.visible_titles("historical_unfinished") == ["删掉的旧任务"]


def test_move_to_today(controller, db):
    todo_id = db.add("挪过来", LAST_WEEK)
    controller.panel.show_today()
    _row(controller.panel, todo_id).move_today_button.click()
    assert controller.panel.visible_titles("historical_unfinished") == []
    assert controller.panel.visible_titles("today_created") == ["挪过来"]
    assert controller.pet.attention_visible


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


def test_missed_midnight_is_caught_by_the_day_check(qapp, db, tmp_path):
    """A laptop asleep over midnight: the single-shot timer never fired."""
    from app.controller import DAY_CHECK_INTERVAL_MS

    today = [TODAY]
    instance = AppController(
        qapp,
        database=db,
        settings_store=_onboarded_store(tmp_path),
        today_provider=lambda: today[0],
        now_provider=lambda: NOW,
        startup_manager=UnsupportedStartupManager(),
        log_dir=tmp_path / "logs",
    )
    try:
        db.add("明天要做", TODAY + timedelta(days=1))
        instance.start()
        assert instance.day_check_timer.isActive()
        assert instance.day_check_timer.interval() == DAY_CHECK_INTERVAL_MS
        assert not instance.pet.attention_visible

        instance._check_day_rollover()  # same day: nothing happens
        assert not instance.pet.attention_visible

        today[0] = TODAY + timedelta(days=1)  # wake up the next morning
        instance._check_day_rollover()
        assert instance.pet.attention_visible
        assert instance.panel.selected_date == today[0]
    finally:
        instance.midnight_timer.stop()
        instance.day_check_timer.stop()
        qapp.removeEventFilter(instance)
        instance.panel.close()
        instance.pet.close()
        instance.tray.hide()
        instance.deleteLater()
