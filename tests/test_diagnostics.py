import logging
import sys

import pytest
from PySide6.QtCore import QObject, Signal

from app.diagnostics import CrashReporter, setup_logging


class Emitter(QObject):
    fired = Signal()


@pytest.fixture
def restore_logging():
    root = logging.getLogger()
    handlers, level, hook = list(root.handlers), root.level, sys.excepthook
    yield
    for handler in root.handlers[:]:
        if handler not in handlers:
            root.removeHandler(handler)
            handler.close()
    root.setLevel(level)
    sys.excepthook = hook


def test_reporter_logs_and_throttles_notifications(caplog):
    clock = [0.0]
    reporter = CrashReporter(clock=lambda: clock[0], interval=60)
    messages = []
    reporter.notifier = messages.append
    error = RuntimeError("boom")
    with caplog.at_level(logging.CRITICAL, logger="todocheck"):
        reporter(RuntimeError, error, error.__traceback__)
        reporter(RuntimeError, error, error.__traceback__)
        clock[0] = 61
        reporter(RuntimeError, error, error.__traceback__)
    assert len(messages) == 2
    assert sum("Uncaught exception" in r.message for r in caplog.records) == 3


def test_reporter_survives_failing_notifier():
    reporter = CrashReporter()

    def broken(_message):
        raise ValueError("tray gone")

    reporter.notifier = broken
    error = RuntimeError("boom")
    reporter(RuntimeError, error, None)


def test_setup_logging_writes_file_and_captures_slot_exceptions(qapp, tmp_path, restore_logging):
    log_file = setup_logging(tmp_path / "logs")
    assert log_file is not None and log_file.exists()

    emitter = Emitter()

    def failing_slot():
        raise RuntimeError("slot exploded")

    emitter.fired.connect(failing_slot)
    emitter.fired.emit()
    for handler in logging.getLogger().handlers:
        handler.flush()
    text = log_file.read_text(encoding="utf-8")
    assert "slot exploded" in text
    assert "Uncaught exception" in text


def test_setup_logging_tolerates_unwritable_directory(tmp_path, restore_logging):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    assert setup_logging(blocker / "logs") is None
