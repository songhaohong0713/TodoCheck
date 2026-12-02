from datetime import date, datetime

import pytest
from PySide6.QtCore import QCoreApplication, QElapsedTimer

from app.controller import WELCOME_TASK, AppController
from app.settings import SettingsStore
from app.startup import UnsupportedStartupManager

TODAY = date(2026, 12, 2)


def _make(qapp, db, tmp_path):
    return AppController(
        qapp,
        database=db,
        settings_store=SettingsStore(tmp_path / "settings.json"),
        today_provider=lambda: TODAY,
        now_provider=lambda: datetime(2026, 12, 2, 9, 0),
        startup_manager=UnsupportedStartupManager(),
        log_dir=tmp_path / "logs",
    )


def _close(qapp, instance):
    instance.midnight_timer.stop()
    instance.day_check_timer.stop()
    instance.celebrate_timer.stop()
    qapp.removeEventFilter(instance)
    instance.panel.close()
    instance.pet.close()
    instance.tray.hide()
    instance.deleteLater()


def _wait_for(predicate, timeout_ms=2000):
    timer = QElapsedTimer()
    timer.start()
    while not predicate() and timer.elapsed() < timeout_ms:
        QCoreApplication.processEvents()
    return predicate()


@pytest.fixture
def messages(monkeypatch):
    shown = []
    from PySide6.QtWidgets import QSystemTrayIcon

    monkeypatch.setattr(QSystemTrayIcon, "showMessage", lambda self, title, *rest: shown.append(title))
    return shown


def test_brand_new_user_gets_welcome_task_and_open_panel(qapp, db, tmp_path, messages):
    instance = _make(qapp, db, tmp_path)
    try:
        instance.start()
        assert [t.title for t in db.list_for_date(TODAY)] == [WELCOME_TASK]
        assert instance.pet.attention_visible
        assert _wait_for(instance.panel.isVisible)
        assert "欢迎使用 TodoCheck" in messages
        assert SettingsStore(tmp_path / "settings.json").load().onboarding_done
    finally:
        _close(qapp, instance)


def test_onboarding_happens_only_once(qapp, db, tmp_path, messages):
    first = _make(qapp, db, tmp_path)
    first.start()
    _close(qapp, first)
    second = _make(qapp, db, tmp_path)
    try:
        second.start()
        assert len(db.list_for_date(TODAY)) == 1
    finally:
        _close(qapp, second)


def test_upgrading_user_is_not_interrupted(qapp, db, tmp_path, messages):
    db.add("老用户的任务", date(2026, 11, 20))
    instance = _make(qapp, db, tmp_path)
    try:
        instance.start()
        assert db.list_for_date(TODAY) == []
        assert "欢迎使用 TodoCheck" not in messages
        assert SettingsStore(tmp_path / "settings.json").load().onboarding_done
        QCoreApplication.processEvents()
        assert not instance.panel.isVisible()
    finally:
        _close(qapp, instance)


def test_settings_round_trip_keeps_onboarding_flag(tmp_path):
    from dataclasses import replace

    store = SettingsStore(tmp_path / "settings.json")
    store.save(replace(store.load(), onboarding_done=True))
    assert store.load().onboarding_done is True
    (tmp_path / "settings.json").write_text('{"onboarding_done": "yes"}', encoding="utf-8")
    assert store.load().onboarding_done is False
