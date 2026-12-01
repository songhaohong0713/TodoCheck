from datetime import date, datetime

import pytest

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
    assert opened == [str(tmp_path / "logs")]
    assert (tmp_path / "logs").is_dir()
