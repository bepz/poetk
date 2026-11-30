"""Widgets for tools' panels, styled to match the overlay."""

from typing import override

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QColor, QMouseEvent, QStandardItemModel
from PySide6.QtWidgets import QComboBox

HEADER_COLOR = "#c8aa6e"
"""Group headers stand out like the titles of the overlay's panels."""


class GroupedComboBox(QComboBox):
    """A drop-down list whose items are grouped under headers.

    Headers only group the items: they can't be chosen, and clicking one
    leaves the list open. Indent the items, e.g. with two spaces, so they
    stand apart from the headers::

        combo = GroupedComboBox()
        combo.add_header("Act 1")
        combo.addItem("  The Riverbank", "G1_1")
    """

    def __init__(self) -> None:
        """Create an empty list."""
        super().__init__()
        self.view().viewport().installEventFilter(self)

    def add_header(self, text: str) -> None:
        """Add ``text`` as a header for the items added after it."""
        self.addItem(text)
        model = self.model()
        assert isinstance(model, QStandardItemModel)  # QComboBox's default model
        header = model.item(self.count() - 1)
        header.setFlags(Qt.ItemFlag.NoItemFlags)
        header.setForeground(QColor(HEADER_COLOR))
        font = header.font()
        font.setBold(True)
        header.setFont(font)

    @override
    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        """Keep the list open when the user clicks a header."""
        if isinstance(event, QMouseEvent) and event.type() in (
            QEvent.Type.MouseButtonPress,
            QEvent.Type.MouseButtonRelease,
        ):
            index = self.view().indexAt(event.position().toPoint())
            if index.isValid() and not index.flags() & Qt.ItemFlag.ItemIsEnabled:
                return True
        return super().eventFilter(watched, event)
