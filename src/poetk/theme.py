"""The overlay's look, for tools whose widgets should match it.

The overlay's style already applies to the widgets on a panel. Use these for
what it can't know, like a label that should look like a heading::

    heading = QLabel("Act 1")
    heading.setStyleSheet(HEADING_STYLE)
"""

from PySide6.QtCore import QSize

GOLD = "#c8aa6e"
"""Titles, headings and accents."""

TEXT = "#e6e1d6"
"""Text."""

DIM = "#a09a8c"
"""Text that is less important, like a hint."""

HEADING_STYLE = f"color: {GOLD}; font-weight: bold;"
"""A style sheet for a label that heads what follows."""

DIM_STYLE = f"color: {DIM};"
"""A style sheet for less important text."""

ICON_SIZE = QSize(18, 18)
"""The size of icons on buttons."""

ICON_BUTTON_WIDTH = 30
"""The width of a button that only shows an icon."""

MIN_TEXT_WIDTH = 120
MIN_TEXT_HEIGHT = 60
"""How small a text box can get, e.g. in a panel the user made small. Text
that doesn't fit scrolls."""
