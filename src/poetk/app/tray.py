"""The icon in the system tray."""

from collections.abc import Callable
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

ICON_PATH = Path(__file__).with_name("icon.svg")


class TrayIcon(QSystemTrayIcon):
    """System tray icon whose menu updates and closes poetk."""

    def __init__(self, on_quit: Callable[[], None]) -> None:
        """Create the icon. ``on_quit`` is called when the user chooses Quit."""
        super().__init__(QIcon(str(ICON_PATH)))
        self.setToolTip("poetk")
        self.menu = QMenu()
        self.update_action = self.menu.addAction("Check for updates")
        """Grayed out unless poetk can update itself, see `UpdateMenuEntry`."""
        self.update_action.setEnabled(False)
        self.quit_action = self.menu.addAction("Quit poetk")
        self.quit_action.triggered.connect(on_quit)
        self.setContextMenu(self.menu)

    def notify(self, message: str) -> None:
        """Show ``message`` in a notification next to the icon."""
        self.showMessage("poetk", message)
