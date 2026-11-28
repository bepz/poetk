"""The poetk desktop application, built on the poetk framework."""

import logging
import sys

from PySide6.QtWidgets import QApplication

from poetk.app.application import Application
from poetk.config import default_config_path
from poetk.tool import discover_tools

__all__ = ["Application", "main"]


def main() -> None:  # pragma: no cover - runs the Qt event loop until the user quits
    """Run poetk until the user quits it from the tray icon."""
    logging.basicConfig(level=logging.INFO)
    qt_app = QApplication(sys.argv)
    qt_app.setQuitOnLastWindowClosed(False)
    app = Application(default_config_path(), discover_tools())
    app.start()
    sys.exit(qt_app.exec())
