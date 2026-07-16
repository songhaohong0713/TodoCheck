"""TodoCheck executable bootstrap."""

import sys

from PySide6.QtWidgets import QApplication

from app.controller import AppController
from app.styles import load_fonts


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("TodoCheck")
    app.setOrganizationName("TodoCheck")
    app.setQuitOnLastWindowClosed(False)
    load_fonts()
    controller = AppController(app)
    controller.start()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
