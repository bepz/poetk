from poetk_economy.panel import PriceList
from PySide6.QtCore import QPoint
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QWidget
from pytestqt.qtbot import QtBot


def drawn(widget: QWidget) -> QImage:
    """What ``widget`` draws itself, over what is behind it."""
    image = QImage(widget.size(), QImage.Format.Format_ARGB32)
    image.fill(QColor(0, 0, 0, 0))
    widget.render(image, QPoint(), renderFlags=QWidget.RenderFlag.DrawChildren)
    return image


def test_header_shows_the_panel_behind_it(qtbot: QtBot) -> None:
    # Filled, it would take the color of Windows' light or dark mode.
    prices = PriceList()
    qtbot.addWidget(prices)
    prices.resize(400, 200)
    prices.show()
    header = prices.header()

    corner = drawn(header).pixelColor(1, 1)

    assert corner.alpha() == 0
