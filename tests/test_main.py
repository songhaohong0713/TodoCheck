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
