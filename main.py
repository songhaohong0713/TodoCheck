"""TodoCheck executable bootstrap."""

import logging
import sys
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

from app import paths
from app.version import __version__
from app.controller import AppController
from app.diagnostics import setup_logging
from app.macos import hide_dock_icon
from app.single_instance import SingleInstance
from app.styles import load_fonts

logger = logging.getLogger("todocheck.main")

EXIT_OK = 0
# A second launch could not reach the running instance.
EXIT_ACTIVATION_FAILED = 2

# Launchers (start.command) pass ``--status-file PATH`` and read back one of
# these words to tell the user what happened, instead of guessing from
# timing. With a status file the launcher reports failures itself, so no
# modal dialog is shown (it would keep the process alive and look like a
# successful start).
STATUS_FILE_FLAG = "--status-file"
STATUS_STARTED = "started"
STATUS_ACTIVATED = "activated"
STATUS_ACTIVATION_FAILED = "activation-failed"

# ``--smoke-test`` starts the full app, checks that bundled resources loaded
# and exits on its own; packaging CI runs it against the frozen build.
SMOKE_TEST_FLAG = "--smoke-test"
EXIT_SMOKE_TEST_FAILED = 3


def bundle_root() -> Path:
    """Where bundled top-level files live: the PyInstaller dir or the repo."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))


REQUIRED_NOTICES = ("LICENSE", "THIRD_PARTY_NOTICES.md", "licenses/LGPL-3.0.txt")


def smoke_test_problems(controller: AppController) -> list[str]:
    problems = []
    for notice in REQUIRED_NOTICES:
        if not (bundle_root() / notice).is_file():
            problems.append(f"missing bundled file: {notice}")
    if controller._pet_pack_warning:
        problems.append(f"pet pack: {controller._pet_pack_warning}")
    if not controller.pet._frames or controller.pet._frames[0].isNull():
        problems.append("pet frames did not load")
    if controller.tray.icon().isNull():
        problems.append("tray icon did not load")
    if controller.panel.calendar_button.icon().isNull():
        problems.append("UI icons did not load")
    return problems


def status_file_from(argv: list[str]) -> Path | None:
    if STATUS_FILE_FLAG in argv:
        index = argv.index(STATUS_FILE_FLAG)
        if index + 1 < len(argv):
            return Path(argv[index + 1])
    return None


def write_status(status_file: Path | None, status: str) -> None:
    if status_file is None:
        return
    try:
        status_file.write_text(status, encoding="utf-8")
    except OSError:
        logger.warning("Cannot write launcher status to %s", status_file, exc_info=True)


def _show_activation_failure() -> None:
    QMessageBox.warning(
        None,
        "TodoCheck",
        "TodoCheck 已经在运行，但没能把它唤到前台。\n"
        "请在菜单栏或系统托盘找到小鸡图标，或退出后重新启动。",
    )


def hand_off_to_primary(
    instance: SingleInstance,
    notify_failure: Callable[[], None] = _show_activation_failure,
    status_file: Path | None = None,
) -> int:
    """Ask the running instance to show today's panel; report if it can't."""
    if instance.notify_primary():
        logger.info("Another instance is running; asked it to show today's panel")
        write_status(status_file, STATUS_ACTIVATED)
        return EXIT_OK
    logger.warning("Another instance holds the lock but did not answer the activation request")
    write_status(status_file, STATUS_ACTIVATION_FAILED)
    if status_file is None:
        notify_failure()
    return EXIT_ACTIVATION_FAILED


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("TodoCheck")
    app.setOrganizationName("TodoCheck")
    app.setQuitOnLastWindowClosed(False)
    status_file = status_file_from(sys.argv)
    smoke_test = SMOKE_TEST_FLAG in sys.argv
    # Set up logging first so second launches and activation-server
    # failures are recorded too.
    setup_logging(paths.log_dir())
    hide_dock_icon()

    instance = SingleInstance(paths.data_dir() / "todocheck.lock")
    if not instance.acquire():
        return hand_off_to_primary(instance, status_file=status_file)

    load_fonts()
    controller = AppController(app)
    instance.activation_requested.connect(controller.show_today)
    controller.start()
    logger.info("TodoCheck %s started", __version__)
    write_status(status_file, STATUS_STARTED)
    smoke_result: list[int] = []
    if smoke_test:
        def finish_smoke_test() -> None:
            problems = smoke_test_problems(controller)
            for problem in problems:
                print(f"smoke test: {problem}", flush=True)
            print(f"TodoCheck {__version__} smoke test {'FAILED' if problems else 'OK'}", flush=True)
            smoke_result.append(EXIT_SMOKE_TEST_FAILED if problems else EXIT_OK)
            controller.shutdown()  # quits the event loop

        QTimer.singleShot(1000, finish_smoke_test)
    try:
        code = app.exec()
    finally:
        instance.release()
    return smoke_result[0] if smoke_result else code


if __name__ == "__main__":
    raise SystemExit(main())
