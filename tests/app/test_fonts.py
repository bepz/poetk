from collections.abc import Iterator

import pytest
from PySide6.QtGui import QFont, QFontDatabase, QFontInfo
from PySide6.QtWidgets import QApplication, QLabel

from poetk.app.fonts import FAMILY, use_bundled_font


@pytest.fixture
def system_font(qapp: QApplication) -> Iterator[QFont]:
    """The font before the test, which is restored for the other tests.

    The bundled font is unloaded too: the test platform has no fonts of its
    own, so it would draw all text in the bundled one, at its sizes.
    """
    font = QApplication.font()
    yield font
    QApplication.setFont(font)
    QFontDatabase.removeAllApplicationFonts()


def test_every_widget_uses_the_bundled_font(system_font: QFont) -> None:
    use_bundled_font()

    assert QFontInfo(QLabel().font()).family() == FAMILY


def test_keeps_the_systems_text_size(system_font: QFont) -> None:
    use_bundled_font()

    assert QApplication.font().pointSizeF() == system_font.pointSizeF()
