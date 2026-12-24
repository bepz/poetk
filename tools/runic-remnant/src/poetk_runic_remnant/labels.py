"""Tabs with prices, drawn over the game at the book's right edge."""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum
from functools import cache
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QWidget

from poetk import theme

FONT_SIZE = 0.42
ICON_SIZE = 0.7
"""How large a tab's text and currency are, in tab heights: the text about as
large as the book's."""


class Worth(Enum):
    """How a price compares with the others that show."""

    BEST = "best"
    """The highest price that shows."""
    FAIR = "fair"
    LOW = "low"
    """Far below the highest price that shows."""


@dataclass(frozen=True)
class PriceLabel:
    """A price, and where it shows."""

    amount: str
    currency: Path
    """The picture of the currency that `amount` is in."""
    middle: float
    """How far down the middle of its row is, in the layer's coordinates."""
    worth: Worth


class PriceTab(QFrame):
    """A price on a tab that sticks out of the book's right edge."""

    def __init__(self, parent: QWidget) -> None:
        """Start empty, as part of ``parent``."""
        super().__init__(parent)
        self._worth = Worth.FAIR
        self._height = 0
        self._currency: Path | None = None
        self._amount = QLabel()
        self._icon = QLabel()
        self._row = QHBoxLayout(self)
        self._row.addWidget(self._amount)
        self._row.addWidget(self._icon)
        theme.style(self, self._style_sheet)

    def text(self) -> str:
        """The amount that shows, like a `QLabel`'s text."""
        return self._amount.text()

    @property
    def currency(self) -> Path | None:
        """The picture of the currency that shows."""
        return self._currency

    @property
    def worth(self) -> Worth:
        """How the price compares with the others that show."""
        return self._worth

    def show_price(self, price: PriceLabel, left: float, height: float) -> None:
        """Show ``price`` on a tab ``height`` high, from ``left`` to the right."""
        if (price.worth, round(height)) != (self._worth, self._height):
            self._worth = price.worth
            self._resize(round(height))
        self._amount.setText(price.amount)
        self._currency = price.currency
        icon_size = round(height * ICON_SIZE)
        icon = _picture(price.currency, icon_size, self.devicePixelRatioF())
        self._icon.setPixmap(icon)
        self.adjustSize()
        self.move(round(left), round(price.middle - height / 2))
        self.show()

    def _resize(self, height: int) -> None:
        self._height = height
        self.setFixedHeight(height)
        margin = round(height * 0.2)
        self._row.setContentsMargins(margin, 0, round(margin * 0.75), 0)
        self._row.setSpacing(round(height * 0.08))
        self.setStyleSheet(self._style_sheet(theme.current()))

    def _style_sheet(self, current: theme.Theme) -> str:
        # The highest price is on a tab filled in the accent, to stand out.
        best = self._worth is Worth.BEST
        color = {
            Worth.BEST: current.background,
            Worth.FAIR: current.text,
            Worth.LOW: current.dim,
        }[self._worth]
        fill = current.accent if best else theme.translucent(current.background, 230)
        border = current.accent if best else current.dim
        radius = round(self._height * 0.15)
        return (
            f"PriceTab {{ background: {fill};"
            f" border: 1px solid {border}; border-left: none;"
            f" border-top-right-radius: {radius}px;"
            f" border-bottom-right-radius: {radius}px; }}"
            f" QLabel {{ color: {color}; background: transparent; border: none;"
            f" font-weight: bold;"
            f" font-size: {max(1, round(self._height * FONT_SIZE))}px; }}"
        )


@cache
def _picture(path: Path, size: int, ratio: float) -> QPixmap:
    """The picture at ``path``, ``size`` large on a screen scaled by ``ratio``."""
    pixels = round(size * ratio)
    picture = QPixmap(str(path)).scaled(
        pixels,
        pixels,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
    picture.setDevicePixelRatio(ratio)
    return picture


class PriceLabels(QWidget):
    """A layer over the screen, with a tab for each price."""

    def __init__(self) -> None:
        """Start without tabs."""
        super().__init__()
        self._tabs: list[PriceTab] = []

    @property
    def labels(self) -> list[PriceTab]:
        """The tabs that show."""
        return [tab for tab in self._tabs if not tab.isHidden()]

    def show_prices(
        self, prices: Sequence[PriceLabel], *, left: float, height: float
    ) -> None:
        """Show a tab for each of ``prices``, and no others.

        Args:
            prices: The prices to show.
            left: Where the tabs start: at the book's right edge.
            height: How high each tab is: as high as a row of the book.
        """
        while len(self._tabs) < len(prices):
            self._tabs.append(PriceTab(self))
        for tab, price in zip(self._tabs, prices, strict=False):
            tab.show_price(price, left, height)
        for tab in self._tabs[len(prices) :]:
            tab.hide()

    def clear(self) -> None:
        """Show no tabs."""
        for tab in self._tabs:
            tab.hide()
