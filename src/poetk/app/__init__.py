"""The poetk desktop application, built on the poetk framework."""

import signal
import sys

import velopack
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QMessageBox

from poetk.app.application import Application
from poetk.app.autostart import stop_starting_with_windows
from poetk.app.fonts import use_bundled_font
from poetk.app.garbage import collect_in_main_thread
from poetk.app.logs import LOG_FILE_NAME, setup_logging
from poetk.app.single_instance import ALREADY_RUNNING, LOCK_FILE_NAME, claim
from poetk.app.updates import find_releases
from poetk.config import default_config_path
from poetk.tool import discover_tools

__all__ = ["Application", "main"]


def main() -> None:  # pragma: no cover - runs the Qt event loop until the user quits
    """Run poetk until the user quits it from the tray icon."""
    if getattr(sys, "frozen", False):
        # Velopack's installer and updater start poetk.exe to let it set
        # itself up, and then this exits. Run from source, there's nothing
        # to set up.
        app = velopack.App()
        app.on_before_uninstall_fast_callback(stop_starting_with_windows)
        app.run()
    config_path = default_config_path()
    qt_app = QApplication(sys.argv)
    collect_in_main_thread(qt_app)
    use_bundled_font()
    # Before logging, so that the poetk that runs has its log to itself.
    lock = claim(config_path.with_name(LOCK_FILE_NAME))
    if lock is None:
        QMessageBox.information(None, "poetk", ALREADY_RUNNING)
        return
    setup_logging(config_path.with_name(LOG_FILE_NAME))
    qt_app.setQuitOnLastWindowClosed(False)
    app = Application(config_path, discover_tools(), releases=find_releases())
    app.start()
    _quit_on_ctrl_c(qt_app, app)
    sys.exit(qt_app.exec())


def _quit_on_ctrl_c(  # pragma: no cover - needs a real SIGINT
    qt_app: QApplication, app: Application
) -> None:
    # Without a handler, the KeyboardInterrupt surfaces inside whichever Python
    # callback Qt calls next, where Qt can't handle it.
    signal.signal(signal.SIGINT, lambda signum, frame: app.quit())
    # Python only runs signal handlers while it executes Python code, so wake it
    # regularly while Qt's event loop is idle.
    timer = QTimer(qt_app)
    timer.timeout.connect(lambda: None)
    timer.start(200)
