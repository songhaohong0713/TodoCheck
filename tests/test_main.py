import main


class FakeInstance:
    def __init__(self, answers):
        self.answers = answers

    def notify_primary(self):
        return self.answers


def test_successful_hand_off_exits_cleanly(caplog):
    failures = []
    with caplog.at_level("INFO", logger="todocheck.main"):
        code = main.hand_off_to_primary(FakeInstance(True), notify_failure=lambda: failures.append(1))
    assert code == main.EXIT_OK
    assert failures == []
    assert "asked it to show" in caplog.text


def test_failed_hand_off_is_reported_and_logged(caplog):
    failures = []
    with caplog.at_level("WARNING", logger="todocheck.main"):
        code = main.hand_off_to_primary(FakeInstance(False), notify_failure=lambda: failures.append(1))
    assert code == main.EXIT_ACTIVATION_FAILED
    assert failures == [1]
    assert "did not answer" in caplog.text


def test_status_file_flag_is_parsed(tmp_path):
    path = tmp_path / "status"
    assert main.status_file_from(["main.py", "--status-file", str(path)]) == path
    assert main.status_file_from(["main.py"]) is None
    assert main.status_file_from(["main.py", "--status-file"]) is None


def test_launcher_gets_status_instead_of_a_blocking_dialog(tmp_path):
    status = tmp_path / "status"
    dialogs = []
    code = main.hand_off_to_primary(
        FakeInstance(False), notify_failure=lambda: dialogs.append(1), status_file=status
    )
    assert code == main.EXIT_ACTIVATION_FAILED
    assert dialogs == []  # the launcher reports it; nothing keeps the process alive
    assert status.read_text(encoding="utf-8") == main.STATUS_ACTIVATION_FAILED


def test_successful_hand_off_writes_activated(tmp_path):
    status = tmp_path / "status"
    assert main.hand_off_to_primary(FakeInstance(True), status_file=status) == main.EXIT_OK
    assert status.read_text(encoding="utf-8") == main.STATUS_ACTIVATED


def test_unwritable_status_file_is_not_fatal(tmp_path):
    main.write_status(tmp_path / "missing-dir" / "status", main.STATUS_STARTED)


def test_smoke_test_checks_pass_for_a_healthy_app(qapp, db, tmp_path):
    from datetime import date

    from app.controller import AppController
    from app.settings import SettingsStore
    from app.startup import UnsupportedStartupManager

    controller = AppController(
        qapp,
        database=db,
        settings_store=SettingsStore(tmp_path / "settings.json"),
        today_provider=lambda: date(2026, 12, 2),
        startup_manager=UnsupportedStartupManager(),
        log_dir=tmp_path / "logs",
    )
    try:
        assert main.smoke_test_problems(controller) == []
        controller._pet_pack_warning = "frames missing"
        assert main.smoke_test_problems(controller) == ["pet pack: frames missing"]
    finally:
        controller.panel.close()
        controller.pet.close()
        controller.tray.hide()
        controller.deleteLater()
