"""The font poetk brings along, so that it looks the same on every PC."""

from pathlib import Path

from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

FONTS = Path(__file__).parent.parent / "fonts"
"""JetBrains Mono's regular, italic, bold and bold italic, and its license."""

FAMILY = "JetBrains Mono"


def use_bundled_font() -> None:
    """Load poetk's font, JetBrains Mono, and make it the font of every widget.

    It keeps the system's text size, so text is as large as in other apps.
    Call it once the `QApplication` exists.
    """
    for file in sorted(FONTS.glob("*.ttf")):
        QFontDatabase.addApplicationFont(str(file))
    font = QApplication.font()
    font.setFamilies([FAMILY])
    QApplication.setFont(font)
