"""TodoCheck executable bootstrap."""

import sys

from PySide6.QtWidgets import QApplication

from app import paths
from app.controller import AppController
from app.diagnostics import setup_logging
from app.macos import hide_dock_icon
from app.single_instance import SingleInstance
from app.styles import load_fonts


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("TodoCheck")
    app.setOrganizationName("TodoCheck")
    app.setQuitOnLastWindowClosed(False)
    hide_dock_icon()

    instance = SingleInstance(paths.data_dir() / "todocheck.lock")
    if not instance.acquire():
        instance.notify_primary()
        return 0

    setup_logging(paths.log_dir())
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
