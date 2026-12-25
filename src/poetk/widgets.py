"""Widgets for tools' panels, styled to match the overlay."""

import math
from pathlib import Path
from typing import override

from PySide6.QtCore import QEvent, QObject, QSize, Qt
from PySide6.QtGui import QColor, QFontMetricsF, QMouseEvent, QStandardItemModel
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QPushButton,
    QSizePolicy,
    QTextBrowser,
)

from poetk import theme
from poetk.theme import (
    ICON_BUTTON_WIDTH,
    ICON_SIZE,
    MIN_TEXT_HEIGHT,
    MIN_TEXT_WIDTH,
)

_LIST_MARKER = "00. "
"""The widest mark Qt puts before a list item that the indent must fit: a
number up to 99. A checkbox or a bullet is narrower."""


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
        theme.follow(self, self._color_headers)

    def add_header(self, text: str) -> None:
        """Add ``text`` as a header for the items added after it."""
        self.addItem(text)
        model = self.model()
        assert isinstance(model, QStandardItemModel)  # QComboBox's default model
        header = model.item(self.count() - 1)
        header.setFlags(Qt.ItemFlag.NoItemFlags)
        header.setForeground(QColor(theme.current().accent))
        font = header.font()
        font.setBold(True)
        header.setFont(font)

    def _color_headers(self, colors: theme.Theme) -> None:
        # Headers are the items that can't be chosen. Qt deletes items, so
        # they are looked up rather than kept.
        model = self.model()
        assert isinstance(model, QStandardItemModel)  # QComboBox's default model
        for row in range(model.rowCount()):
            item = model.item(row)
            if item.flags() == Qt.ItemFlag.NoItemFlags:
                item.setForeground(QColor(colors.accent))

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

    Its preferred size is ``width`` wide and as tall as the text, up to
    ``max_height``. In a panel the user made larger, it fills the space it
    gets; it can also shrink to a small box. Text that doesn't fit scrolls.
    Links open in the browser.
    """

    def __init__(self, width: int, max_height: int | None = None) -> None:
        """Create an empty view.

        Args:
            width: The preferred width, at which the text wraps.
            max_height: The tallest it wants to be. `None`: as tall as the text.
        """
        super().__init__()
        self._width = width
        self._max_height = max_height
        self._text_height = 0
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse)
        self.setOpenExternalLinks(True)
        theme.style(
            self, lambda colors: f"background: transparent; color: {colors.text};"
        )
        self.document().setDocumentMargin(0)

    def show_markdown(self, markdown: str) -> None:
        """Show ``markdown`` rendered."""
        # Qt indents lists by 40 pixels, too much for a narrow panel, but the
        # marks before the items must fit, or they are cut off.
        marker = QFontMetricsF(self.font()).horizontalAdvance(_LIST_MARKER)
        self.document().setIndentWidth(math.ceil(marker))
        self.setMarkdown(markdown)
        self._measure()

    def show_text(self, text: str) -> None:
        """Show ``text`` as it is, e.g. a message that names a file."""
        self.setPlainText(text)
        self._measure()

    def text(self) -> str:
        """The text shown, without Markdown syntax, like `QLabel.text`."""
        return self.toPlainText()

    @property
    def max_height(self) -> int | None:
        """The tallest it wants to be, or `None`: as tall as the text.

        Taller text scrolls.
        """
        return self._max_height

    @max_height.setter
    def max_height(self, max_height: int | None) -> None:
        self._max_height = max_height
        self.updateGeometry()

    @override
    def sizeHint(self) -> QSize:
        """``width`` wide, and as tall as the text, up to ``max_height``."""
        return QSize(self._width, self._preferred_height())

    @override
    def minimumSizeHint(self) -> QSize:
        """A small box, or less for short text."""
        return QSize(MIN_TEXT_WIDTH, min(self._preferred_height(), MIN_TEXT_HEIGHT))

    def _preferred_height(self) -> int:
        if self._max_height is None:
            return self._text_height
        return min(self._text_height, self._max_height)

    def _measure(self) -> None:
        """Find out how tall the text is at the preferred width."""
        # A copy, as the view lays out its own document at its actual width.
        document = self.document().clone()
        document.setTextWidth(self._width)
        self._text_height = math.ceil(document.size().height())
        self.updateGeometry()


def icon_button(icon: Path, tooltip: str) -> QPushButton:
    """A button that shows only ``icon``, an image file, like the overlay's own.

    The ``tooltip`` says what it does, as there is no text. An SVG icon
    shows in the theme's accent, see `poetk.theme.icon`.
    """
    button = QPushButton(theme.icon(icon), "")
    button.setIconSize(ICON_SIZE)
    button.setToolTip(tooltip)
    button.setFixedWidth(ICON_BUTTON_WIDTH)
    return button
