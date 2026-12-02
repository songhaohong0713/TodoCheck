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
