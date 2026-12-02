"""Log files and last-resort error reporting.

TodoCheck normally runs under ``pythonw`` (or as a windowed executable) where
there is no console, so uncaught exceptions would otherwise vanish silently.
"""

from __future__ import annotations

import logging
import sys
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path
from types import TracebackType
from typing import Callable

from PySide6.QtCore import QtMsgType, qInstallMessageHandler

LOG_FILE_NAME = "todocheck.log"
LOG_MAX_BYTES = 1_000_000
LOG_BACKUP_COUNT = 3
NOTIFY_INTERVAL_SECONDS = 60.0

logger = logging.getLogger("todocheck")

ErrorNotifier = Callable[[str], None]


class CrashReporter:
    """Log uncaught exceptions and tell the user, at most once per interval."""

    def __init__(
        self,
        clock: Callable[[], float] = time.monotonic,
        interval: float = NOTIFY_INTERVAL_SECONDS,
    ) -> None:
        self._clock = clock
        self._interval = interval
        self._last_notified: float | None = None
        self.notifier: ErrorNotifier | None = None

    def __call__(
        self,
        exc_type: type[BaseException],
        exc_value: BaseException,
        exc_traceback: TracebackType | None,
    ) -> None:
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return
        logger.critical(
            "Uncaught exception",
            exc_info=(exc_type, exc_value, exc_traceback),
        )
        self._notify()

    def _notify(self) -> None:
        if self.notifier is None:
            return
        now = self._clock()
        if self._last_notified is not None and now - self._last_notified < self._interval:
            return
        self._last_notified = now
        try:
            self.notifier("TodoCheck 遇到了一个错误，详情已记录到日志。")
        except Exception:  # noqa: BLE001 - reporting must never raise
            logger.exception("Failed to show error notification")


crash_reporter = CrashReporter()


def setup_logging(log_dir: Path, *, level: int = logging.INFO) -> Path | None:
    """Configure rotating file logging plus exception and Qt message hooks.

    Returns the log file path, or ``None`` when the directory is unwritable
    (the app keeps running without a log file in that case).
    """
    root = logging.getLogger()
    root.setLevel(level)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    log_file: Path | None = log_dir / LOG_FILE_NAME
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
        handler: logging.Handler = RotatingFileHandler(
            log_file,
            maxBytes=LOG_MAX_BYTES,
            backupCount=LOG_BACKUP_COUNT,
            encoding="utf-8",
        )
    except OSError:
        log_file = None
        handler = logging.NullHandler()
    handler.setFormatter(formatter)
    root.addHandler(handler)
    if sys.stderr is not None:
        console = logging.StreamHandler()
        console.setFormatter(formatter)
        console.setLevel(logging.WARNING)
        root.addHandler(console)

    sys.excepthook = crash_reporter
    qInstallMessageHandler(_qt_message_handler)
    logger.info("TodoCheck starting (Python %s, %s)", sys.version.split()[0], sys.platform)
    return log_file


_QT_LEVELS = {
    QtMsgType.QtDebugMsg: logging.DEBUG,
    QtMsgType.QtInfoMsg: logging.INFO,
    QtMsgType.QtWarningMsg: logging.WARNING,
    QtMsgType.QtCriticalMsg: logging.ERROR,
    QtMsgType.QtFatalMsg: logging.CRITICAL,
}


def _qt_message_handler(message_type: QtMsgType, context, message: str) -> None:
    del context
    logging.getLogger("todocheck.qt").log(
        _QT_LEVELS.get(message_type, logging.WARNING), "%s", message
    )
