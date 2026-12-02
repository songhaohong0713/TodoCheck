"""TodoCheck executable bootstrap."""

import logging
import sys
from typing import Callable

from PySide6.QtWidgets import QApplication, QMessageBox

from app import paths
from app.controller import AppController
from app.diagnostics import setup_logging
from app.macos import hide_dock_icon
from app.single_instance import SingleInstance
from app.styles import load_fonts

logger = logging.getLogger("todocheck.main")

EXIT_OK = 0
# A second launch could not reach the running instance; start.command and
# other launchers use this to tell the user instead of claiming success.
EXIT_ACTIVATION_FAILED = 2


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
) -> int:
    """Ask the running instance to show today's panel; report if it can't."""
    if instance.notify_primary():
        logger.info("Another instance is running; asked it to show today's panel")
        return EXIT_OK
    logger.warning("Another instance holds the lock but did not answer the activation request")
    notify_failure()
    return EXIT_ACTIVATION_FAILED


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("TodoCheck")
    app.setOrganizationName("TodoCheck")
    app.setQuitOnLastWindowClosed(False)
    # Set up logging first so second launches and activation-server
    # failures are recorded too.
    setup_logging(paths.log_dir())
    hide_dock_icon()

    instance = SingleInstance(paths.data_dir() / "todocheck.lock")
    if not instance.acquire():
        return hand_off_to_primary(instance)

    load_fonts()
    controller = AppController(app)
    instance.activation_requested.connect(controller.show_today)
    controller.start()
    try:
        return app.exec()
    finally:
        instance.release()


if __name__ == "__main__":
    raise SystemExit(main())
