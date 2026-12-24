from poetk_runic_remnant.custom_values import currency_picture
from poetk_runic_remnant.labels import PriceLabel, PriceLabels, PriceTab, Worth
from PySide6.QtGui import QColor
from pytestqt.qtbot import QtBot

from poetk import PriceUnit, theme


def fill(tab: PriceTab) -> QColor:
    """The colour that ``tab`` is filled with, left of its text."""
    picture = tab.grab().toImage()
    return picture.pixelColor(1, picture.height() // 2)


def test_fills_the_tab_of_the_highest_price_in_the_accent(qtbot: QtBot) -> None:
    layer = PriceLabels()
    qtbot.addWidget(layer)
    exalted = currency_picture(PriceUnit.EXALTED)
    layer.show_prices(
        [
            PriceLabel("5.85", exalted, 50, Worth.BEST),
            PriceLabel("4.46", exalted, 100, Worth.FAIR),
            PriceLabel("1.13", exalted, 150, Worth.LOW),
        ],
        left=10,
        height=40,
    )

    best, fair, low = layer.labels

    accent = QColor(theme.current().accent)
    assert fill(best) == accent
    assert fill(fair) != accent
    assert fill(low) != accent
