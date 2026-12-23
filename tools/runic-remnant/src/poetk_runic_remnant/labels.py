"""Labels with prices, drawn over the game next to the book's rows."""

from collections.abc import Sequence
from dataclasses import dataclass

from PySide6.QtWidgets import QLabel, QWidget

from poetk import theme


@dataclass(frozen=True)
class PriceLabel:
    """A price, and where it shows."""

    text: str
    left: float
    middle: float
    """How far down its middle is, as `left` in the layer's coordinates."""


class PriceLabels(QWidget):
    """A layer over the screen, with a label for each price."""

    def __init__(self) -> None:
        """Start without labels."""
        super().__init__()
        self._labels: list[QLabel] = []

    @property
    def labels(self) -> list[QLabel]:
        """The labels that show."""
        return [label for label in self._labels if not label.isHidden()]

    def show_prices(self, prices: Sequence[PriceLabel]) -> None:
        """Show a label for each of ``prices``, and no others."""
        while len(self._labels) < len(prices):
            self._labels.append(self._new_label())
        for label, price in zip(self._labels, prices, strict=False):
            label.setText(price.text)
            label.adjustSize()
            label.move(round(price.left), round(price.middle - label.height() / 2))
            label.show()
        for label in self._labels[len(prices) :]:
            label.hide()

    def _new_label(self) -> QLabel:
        label = QLabel(self)
        theme.style(
            label,
            lambda current: (
                f"color: {current.accent}; font-weight: bold; padding: 2px 6px;"
                f"background: {theme.translucent(current.background, 220)};"
                f"border: 1px solid {current.accent}; border-radius: 4px;"
            ),
        )
        return label
