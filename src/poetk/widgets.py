"""Widgets for tools' panels, styled to match the overlay."""

import math
from typing import override

from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtGui import QColor, QMouseEvent, QStandardItemModel
from PySide6.QtWidgets import QComboBox, QFrame, QSizePolicy, QTextBrowser

HEADER_COLOR = "#c8aa6e"
"""Group headers stand out like the titles of the overlay's panels."""

TEXT_COLOR = "#e6e1d6"
"""The color of text on the overlay's panels."""

LIST_INDENT = 14
"""Qt indents lists by 40 pixels, too much for a narrow panel."""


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


class MarkdownView(QTextBrowser):
    """Shows Markdown like a label: no frame, and as tall as its text.

    Text taller than ``max_height`` scrolls. Links open in the browser.
    """

    def __init__(self, width: int, max_height: int | None = None) -> None:
        """Create an empty view.

        Args:
            width: The text wraps at this width, so it doesn't stretch the panel.
            max_height: Text taller than this scrolls. `None`: never scroll.
        """
        super().__init__()
        self._width = width
        self._max_height = max_height
        self.setFixedWidth(width)
        # Text views like to grow, which would stretch the panel to the screen.
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse)
        self.setOpenExternalLinks(True)
        self.setStyleSheet(f"background: transparent; color: {TEXT_COLOR};")
        self.document().setDocumentMargin(0)

    def show_markdown(self, markdown: str) -> None:
        """Show ``markdown`` rendered."""
        self.document().setIndentWidth(LIST_INDENT)
        self.setMarkdown(markdown)
        self._fit_height()

    def show_text(self, text: str) -> None:
        """Show ``text`` as it is, e.g. a message that names a file."""
        self.setPlainText(text)
        self._fit_height()

    def text(self) -> str:
        """The text shown, without Markdown syntax."""
        return self.toPlainText()

    def set_max_height(self, max_height: int | None) -> None:
        """Let text up to ``max_height`` tall show without scrolling."""
        self._max_height = max_height
        self._fit_height()

    def _fit_height(self) -> None:
        self.document().setTextWidth(self._width)
        height = math.ceil(self.document().size().height())
        scrolls = self._max_height is not None and height > self._max_height
        self.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
            if scrolls
            else Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.setFixedHeight(min(height, self._max_height) if scrolls else height)
