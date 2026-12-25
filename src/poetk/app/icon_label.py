"""A label that shows an icon in the theme's colors, also after the theme changes."""

from pathlib import Path

from PySide6.QtCore import QSize
from PySide6.QtWidgets import QLabel

from poetk import theme
from poetk.theme import ICON_SIZE


class IconLabel(QLabel):
    """Shows the icon in an image file, drawn again when the theme changes.

    A label keeps the picture it was given, so an icon set on a plain label
    keeps the colors of the theme at that time.
    """

    def __init__(self, icon: Path | None = None, size: QSize = ICON_SIZE) -> None:
        """Show ``icon`` at ``size``, or nothing while it is `None`."""
        super().__init__()
        self._icon = icon
        self._size = size
        theme.follow(self, self._show)

    @property
    def icon(self) -> Path | None:
        """The image file of the icon it shows."""
        return self._icon

    @icon.setter
    def icon(self, icon: Path | None) -> None:
        self._icon = icon
        self._show(theme.current())

    def _show(self, _theme: theme.Theme) -> None:
        if self._icon is None:
            self.clear()
        else:
            self.setPixmap(theme.icon(self._icon).pixmap(self._size))
