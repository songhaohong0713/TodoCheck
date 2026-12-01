from datetime import date, datetime
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QSystemTrayIcon

from app.controller import AppController
from app.settings import SettingsStore
from app.startup import UnsupportedStartupManager

TODAY = date(2026, 12, 1)


@pytest.fixture
def controller(qapp, db, tmp_path):
    instance = AppController(
        qapp,
        database=db,
        settings_store=SettingsStore(tmp_path / "settings.json"),
        today_provider=lambda: TODAY,
        now_provider=lambda: datetime(2026, 12, 1, 9, 0),
        startup_manager=UnsupportedStartupManager(),
    )
    yield instance
    instance.midnight_timer.stop()
    instance.celebrate_timer.stop()
    qapp.removeEventFilter(instance)
    instance.panel.close()
    instance.pet.close()
    instance.tray.hide()
    instance.deleteLater()


def test_unsupported_startup_hides_menu_entries(controller):
    assert not controller.startup_action.isVisible()
    menu = controller.pet.create_context_menu()
    labels = {action.text(): action for action in menu.actions()}
    assert not labels["开机启动"].isVisible()


def test_tray_menu_offers_log_directory(controller, monkeypatch, tmp_path):
    opened = []
    monkeypatch.setattr(
        "app.controller.QDesktopServices.openUrl", lambda url: opened.append(url.toLocalFile())
    )
    controller.log_dir = tmp_path / "logs"
    controller.logs_action.trigger()
    assert [Path(item) for item in opened] == [tmp_path / "logs"]
    assert (tmp_path / "logs").is_dir()


def test_drag_end_saves_settings_once(controller, tmp_path, monkeypatch):
    saves = []
    monkeypatch.setattr(controller.settings_store, "save", lambda settings: saves.append(settings))
    for x in range(10):
        controller.pet.dragged.emit(QPoint(200 + x, 200))
    assert saves == []
    controller.pet.move(210, 200)
    controller.pet.position_changed.emit(QPoint(210, 200))
    assert len(saves) == 1
    controller.pet.position_changed.emit(QPoint(210, 200))
    assert len(saves) == 1  # unchanged position is not rewritten


def test_screen_change_without_movement_does_not_write(controller, monkeypatch):
    controller._settle_pet(controller.pet.pos())
    saves = []
    monkeypatch.setattr(controller.settings_store, "save", lambda settings: saves.append(settings))
    controller._screen_geometry_changed()
    assert saves == []


def test_start_purges_deletions_left_by_a_previous_run(controller, db):
    stale = db.add("上次没删干净", TODAY)
    db.soft_delete(stale, now=datetime(2026, 11, 30, 23, 0))
    controller.start()
    with db._connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM todos WHERE id = ?", (stale,)).fetchone()[0] == 0


def test_shutdown_finalizes_pending_delete(controller, db):
    todo_id = db.add("删掉我", TODAY)
    controller.panel.refresh()
    controller.panel._delete(todo_id)
    controller.shutdown()
    with db._connect() as connection:
        assert connection.execute("SELECT COUNT(*) FROM todos WHERE id = ?", (todo_id,)).fetchone()[0] == 0


def test_menu_bar_click_does_not_toggle_panel_on_macos(controller, monkeypatch):
    toggles = []
    monkeypatch.setattr(controller, "toggle_panel", lambda: toggles.append(True))
    monkeypatch.setattr("app.controller.IS_MACOS", True)
    controller._tray_activated(QSystemTrayIcon.ActivationReason.Trigger)
    assert toggles == []
    monkeypatch.setattr("app.controller.IS_MACOS", False)
    controller._tray_activated(QSystemTrayIcon.ActivationReason.Trigger)
    assert toggles == [True]


def test_spurious_deactivation_right_after_opening_is_ignored(controller, monkeypatch):
    clock = [100.0]
    controller._monotonic = lambda: clock[0]
    controller.toggle_panel()
    assert controller.panel.isVisible()
    monkeypatch.setattr(controller.app, "activeWindow", lambda: None)

    clock[0] = 100.1
    controller._dismiss_deactivated_panel()
    assert controller.panel.isVisible()

    clock[0] = 101.0
    controller._dismiss_deactivated_panel()
    assert not controller.panel.isVisible()


def test_opening_panel_activates_app_on_macos(controller, monkeypatch):
    calls = []
    monkeypatch.setattr("app.controller.IS_MACOS", True)
    monkeypatch.setattr("app.controller.activate_app", lambda: calls.append(True))
    controller.toggle_panel()
    assert calls == [True]
    controller.toggle_panel()
    assert calls == [True]  # closing does not re-activate
