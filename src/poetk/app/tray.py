"""The icon in the system tray."""

from collections.abc import Callable

from PySide6.QtWidgets import QApplication, QMenu, QStyle, QSystemTrayIcon


class TrayIcon(QSystemTrayIcon):
    """System tray icon whose menu closes poetk."""

    def __init__(self, on_quit: Callable[[], None]) -> None:
        """Create the icon. ``on_quit`` is called when the user chooses Quit."""
        icon = QApplication.style().standardIcon(QStyle.StandardPixmap.SP_ComputerIcon)
        super().__init__(icon)
        self.setToolTip("poetk")
        self._menu = QMenu()
        self.quit_action = self._menu.addAction("Quit poetk")
        self.quit_action.triggered.connect(on_quit)
        self.setContextMenu(self._menu)
