from datetime import date, datetime
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint
from PySide6.QtWidgets import QSystemTrayIcon

from app.controller import AppController
from app.settings import SettingsStore
from app.startup import UnsupportedStartupManager

TODAY = date(2026, 12, 1)


def _onboarded_store(tmp_path):
    """Settings for a returning user, so onboarding does not open the panel."""
    path = tmp_path / "settings.json"
    path.write_text('{"onboarding_done": true}', encoding="utf-8")
    return SettingsStore(path)


@pytest.fixture
def controller(qapp, db, tmp_path):
    instance = AppController(
        qapp,
        database=db,
        settings_store=_onboarded_store(tmp_path),
        today_provider=lambda: TODAY,
        now_provider=lambda: datetime(2026, 12, 1, 9, 0),
        startup_manager=UnsupportedStartupManager(),
    )
    yield instance
    instance.midnight_timer.stop()
    instance.day_check_timer.stop()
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


def _click_window(window, pos, *, press_only=False):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    QTest.mousePress(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pos)
    if not press_only:
        QTest.mouseRelease(window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, pos)


def test_clicking_pet_again_closes_panel(controller, qapp):
    controller.start()
    controller._monotonic = lambda: 1000.0
    pet_window = controller.pet.windowHandle()
    center = QPoint(controller.pet.width() // 2, controller.pet.height() // 2)

    _click_window(pet_window, center)
    qapp.processEvents()
    assert controller.panel.isVisible()

    controller._monotonic = lambda: 2000.0
    _click_window(pet_window, center, press_only=True)
    qapp.processEvents()
    assert controller.panel.isVisible(), "pressing the pet must not outside-dismiss"
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    QTest.mouseRelease(pet_window, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, center)
    qapp.processEvents()
    assert not controller.panel.isVisible()


def test_clicking_another_window_still_dismisses_panel(controller, qapp):
    from PySide6.QtWidgets import QWidget

    controller.start()
    controller._monotonic = lambda: 1000.0
    controller.toggle_panel()
    controller._monotonic = lambda: 2000.0
    other = QWidget()
    other.setGeometry(1200, 50, 100, 100)
    other.show()
    qapp.processEvents()
    try:
        _click_window(other.windowHandle(), QPoint(10, 10))
        qapp.processEvents()
        assert not controller.panel.isVisible()
    finally:
        other.close()
        other.deleteLater()


def test_deactivation_while_pressing_pet_keeps_panel(controller, monkeypatch):
    controller._monotonic = lambda: 1000.0
    controller.toggle_panel()
    controller._monotonic = lambda: 2000.0
    controller.pet.show()
    monkeypatch.setattr(controller.app, "activeWindow", lambda: None)
    monkeypatch.setattr(
        "app.controller.QCursor.pos", lambda: controller.pet.frameGeometry().center()
    )
    controller._dismiss_deactivated_panel()
    assert controller.panel.isVisible()


def test_existing_stale_startup_entry_is_shown_on_and_repaired(qapp, db, tmp_path):
    from app.startup import LaunchAgentStartupManager

    agents = tmp_path / "agents"
    LaunchAgentStartupManager(agents, arguments=["/old/TodoCheck"]).set_enabled(True)
    manager = LaunchAgentStartupManager(agents, arguments=["/new/TodoCheck"])
    instance = AppController(
        qapp,
        database=db,
        settings_store=_onboarded_store(tmp_path),
        today_provider=lambda: TODAY,
        now_provider=lambda: datetime(2026, 12, 1, 9, 0),
        startup_manager=manager,
        log_dir=tmp_path / "logs",
    )
    try:
        assert instance.startup_action.isChecked()
        assert manager._registered_arguments() == manager.program_arguments()
        instance.startup_action.trigger()  # user turns it off
        assert not manager.plist_path.exists()
    finally:
        instance.panel.close()
        instance.pet.close()
        instance.tray.hide()
        instance.deleteLater()


def test_show_today_brings_an_open_panel_to_front(controller, monkeypatch):
    controller._monotonic = lambda: 1000.0
    controller.toggle_panel()
    raised, activated = [], []
    monkeypatch.setattr(controller.panel, "raise_", lambda: raised.append(True))
    monkeypatch.setattr(controller.panel, "activateWindow", lambda: activated.append(True))
    controller.show_today()
    assert controller.panel.isVisible()
    assert raised and activated


def test_database_read_failure_keeps_pet_state_and_never_celebrates(controller, db, monkeypatch):
    import sqlite3

    db.add("今天的事", TODAY)
    controller.start()
    assert controller.pet.state == "attention"

    def broken(_day):
        raise sqlite3.OperationalError("disk I/O error")

    monkeypatch.setattr(db, "has_unfinished_on", broken)
    controller._completion_changed(1, True)
    controller._tasks_changed()
    assert controller.pet.state == "attention"
    assert controller.pet.attention_visible
    assert not controller.celebrate_timer.isActive()


def test_new_release_is_announced_once_and_offered_in_menu(controller, monkeypatch, tmp_path):
    from app.updates import Release

    shown, opened = [], []
    monkeypatch.setattr(controller.tray, "showMessage", lambda title, *rest: shown.append(title))
    monkeypatch.setattr("app.controller.QDesktopServices.openUrl", lambda url: opened.append(url.toString()))
    release = Release("0.3.0", "https://github.com/songhaohong0713/TodoCheck/releases/tag/v0.3.0")
    controller.update_checker.latest = release

    controller._update_available(release)
    controller._update_available(release)  # e.g. the next daily check
    assert shown == ["TodoCheck 有新版本"]
    assert controller.update_action.isVisible()
    assert controller.update_action.text() == "下载新版本 0.3.0"
    controller.update_action.trigger()
    assert opened == [release.url]


def test_update_checks_can_be_turned_off(controller):
    controller.start()
    assert controller.update_checker._timer.isActive()
    controller.check_updates_action.trigger()
    assert not controller.settings.check_updates
    assert not controller.update_checker._timer.isActive()
    assert not controller.settings_store.load().check_updates


def test_feedback_opens_issue_form_and_log_folder(controller, monkeypatch, tmp_path):
    opened = []
    monkeypatch.setattr("app.controller.QDesktopServices.openUrl", lambda url: opened.append(url))
    controller.log_dir = tmp_path / "logs"
    controller.feedback_action.trigger()
    assert opened[0].host() == "github.com"
    assert opened[0].path().endswith("/issues/new")
    assert Path(opened[1].toLocalFile()) == tmp_path / "logs"

    opened.clear()
    controller.pet.feedback_requested.emit()
    assert len(opened) == 2


def test_pet_menu_offers_feedback_and_keeps_hide_rule(controller):
    menu = controller.pet.create_context_menu()
    labels = [action.text() for action in menu.actions()]
    assert "反馈问题…" in labels
    hide = next(action for action in menu.actions() if action.text() == "暂时隐藏")
    assert hide.isVisible() == controller._tray_available
