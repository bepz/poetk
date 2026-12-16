"""Tells the user over the game that poetk is ready, and what went wrong."""

from collections.abc import Sequence
from typing import override

from PySide6.QtCore import (
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSequentialAnimationGroup,
    Qt,
)
from PySide6.QtGui import QColor, QFont, QPainter, QPaintEvent, QPen, QResizeEvent
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from poetk import theme
from poetk.app.tray import ICON_PATH
from poetk.overlay import Overlay
from poetk.theme import Theme, translucent

SHOW_MS = 5000
"""How long the notice stays, without problems to read."""

SHOW_MS_PER_PROBLEM = 4000
"""How much longer it stays for each problem."""

FADE_IN_MS = 400
FADE_OUT_MS = 800

_TOP_MARGIN = 40
"""Between the top of the screen and the notice."""

_EMBLEM_SIZE = 64
_EMBLEM_OVERLAP = 26
"""How far the emblem reaches into the card."""

_HEXAGON = "hexagon"
"""The app icon's element without the square behind it."""

_HEXAGON_HEIGHT = 40

_MAX_PROBLEM_WIDTH = 560

_SIGN_SIZE = 14
"""Width and height of the sign in front of each problem."""


class StartupNotice(QWidget):
    """A banner at the top of the overlay: poetk is ready, and its problems.

    The overlay's emblem overlaps a card with the text. It follows the
    theme, and lets every click through to the game.
    """

    def __init__(self, shortcut: str, problems: Sequence[str]) -> None:
        """Make the notice. Call `show_on` to show it.

        Args:
            shortcut: The shortcut that switches the overlay's mode.
            problems: What the user should fix, one sentence each.
        """
        super().__init__()
        self.banner = _Banner(shortcut, problems)
        # Centered between stretches rather than by alignment: a layout
        # measures an aligned widget's height at its own full width, where
        # wrapped problems take fewer lines than in the narrower banner.
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(self.banner)
        row.addStretch()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, _TOP_MARGIN, 0, 0)
        layout.addLayout(row)
        layout.addStretch()

        fade = QGraphicsOpacityEffect(self.banner)
        self.banner.setGraphicsEffect(fade)
        self.animation = QSequentialAnimationGroup(self)
        """Fades the notice in, keeps it, and fades it out."""
        self.animation.addAnimation(_fade(fade, 0.0, 1.0, FADE_IN_MS))
        self.animation.addPause(SHOW_MS + SHOW_MS_PER_PROBLEM * len(problems))
        self.animation.addAnimation(_fade(fade, 1.0, 0.0, FADE_OUT_MS))

    def show_on(self, overlay: Overlay) -> None:
        """Show the notice on ``overlay``, and remove it once it faded out."""
        overlay.add_layer(self)
        self.animation.finished.connect(lambda: overlay.remove_layer(self))
        self.animation.start()


def _fade(
    effect: QGraphicsOpacityEffect, start: float, end: float, duration_ms: int
) -> QPropertyAnimation:
    animation = QPropertyAnimation(effect, b"opacity")
    animation.setStartValue(start)
    animation.setEndValue(end)
    animation.setDuration(duration_ms)
    return animation


class _Banner(QWidget):
    """The emblem, overlapping the left edge of the card."""

    def __init__(self, shortcut: str, problems: Sequence[str]) -> None:
        super().__init__()
        self.card = QFrame(self)
        self.card.setObjectName("notice")
        theme.style(self.card, _card_style)
        text = QVBoxLayout(self.card)
        inset = _EMBLEM_SIZE - _EMBLEM_OVERLAP
        text.setContentsMargins(_EMBLEM_OVERLAP + 14, 12, 24, 12)
        text.setSpacing(4)
        # The name is always written in lowercase.
        text.addWidget(_label("poetk", "title", 20, bold=True, small_caps=False))
        text.addWidget(_label("Is ready and running in the background", "message", 15))
        text.addLayout(_shortcut_line(shortcut))
        for problem in problems:
            text.addLayout(_problem_line(problem))

        layout = QVBoxLayout(self)
        layout.setContentsMargins(inset, 0, 0, 0)
        layout.addWidget(self.card)
        self.setMinimumHeight(_EMBLEM_SIZE)
        # Only as wide as the text needs, though the key caps' line stretches.
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Preferred)
        self.emblem = _Emblem(self)

    @override
    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self.emblem.move(0, (self.height() - _EMBLEM_SIZE) // 2)
        self.emblem.raise_()


class _Emblem(QWidget):
    """poetk's hexagon in a circle in the theme's colors."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setFixedSize(_EMBLEM_SIZE, _EMBLEM_SIZE)
        self._icon = QSvgRenderer(str(ICON_PATH))
        theme.follow(self, self._repaint)

    def _repaint(self, _theme: Theme) -> None:
        self.update()

    @override
    def paintEvent(self, event: QPaintEvent) -> None:
        colors = theme.current()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(colors.accent), 2))
        painter.setBrush(QColor(colors.background))
        painter.drawEllipse(QRectF(self.rect()).adjusted(1, 1, -1, -1))
        hexagon = self._icon.boundsOnElement(_HEXAGON)
        icon = QRectF(0, 0, hexagon.width(), hexagon.height())
        icon.setSize(icon.size() * (_HEXAGON_HEIGHT / hexagon.height()))
        icon.moveCenter(QRectF(self.rect()).center())
        self._icon.render(painter, _HEXAGON, icon)


def _shortcut_line(shortcut: str) -> QHBoxLayout:
    """The shortcut's keys as key caps, then what it does."""
    line = QHBoxLayout()
    line.setSpacing(4)
    # Shortcuts only take letters, digits, Space and F-keys, never a plus.
    for index, key in enumerate(shortcut.split("+")):
        if index:
            line.addWidget(_label("+", "hint", 13, small_caps=False))
        line.addWidget(_label(key, "key", 13, small_caps=False))
    line.addSpacing(2)
    line.addWidget(_label("opens the overlay", "hint", 13))
    line.addStretch()
    return line


def _problem_line(problem: str) -> QHBoxLayout:
    """The problem behind a sign that marks it as one."""
    label = _label(problem, "problem", 13)
    label.setWordWrap(True)
    label.setMaximumWidth(_MAX_PROBLEM_WIDTH)
    sign = _ProblemSign()
    line = QHBoxLayout()
    line.setSpacing(8)
    # Centers the sign on the first line of the problem, however it wraps.
    first_line = label.fontMetrics().height()
    sign.setContentsMargins(0, max(0, (first_line - _SIGN_SIZE) // 2), 0, 0)
    sign.setFixedHeight(max(first_line, _SIGN_SIZE))
    line.addWidget(
        sign, alignment=Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop
    )
    line.addWidget(label, stretch=1)
    return line


class _ProblemSign(QWidget):
    """A ring with an exclamation mark in the theme's error color."""

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("sign")
        self.setFixedWidth(_SIGN_SIZE)
        theme.follow(self, self._repaint)

    def _repaint(self, _theme: Theme) -> None:
        self.update()

    @override
    def paintEvent(self, event: QPaintEvent) -> None:
        color = QColor(theme.current().error)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        top = self.contentsMargins().top()
        ring = QRectF(0, top, _SIGN_SIZE, _SIGN_SIZE).adjusted(0.75, 0.75, -0.75, -0.75)
        painter.setPen(QPen(color, 1.5))
        painter.drawEllipse(ring)
        center = ring.center().x()
        unit = _SIGN_SIZE / 14
        painter.drawLine(
            QPointF(center, top + 3.5 * unit), QPointF(center, top + 8 * unit)
        )
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawEllipse(QPointF(center, top + 10.5 * unit), 1.0, 1.0)


def _label(
    text: str,
    name: str,
    pixel_size: int,
    *,
    bold: bool = False,
    small_caps: bool = True,
) -> QLabel:
    label = QLabel(text)
    label.setObjectName(name)
    # Style sheets can't set small caps, and their font size would replace
    # the whole font, so the font is set here and the style sheet only colors.
    font = QFont("Georgia")
    if small_caps:
        font.setCapitalization(QFont.Capitalization.SmallCaps)
    font.setLetterSpacing(QFont.SpacingType.PercentageSpacing, 104)
    font.setPixelSize(pixel_size)
    font.setBold(bold)
    label.setFont(font)
    return label


def _card_style(colors: Theme) -> str:
    return f"""
QFrame#notice {{
    background-color: {translucent(colors.background, 217)};
    border: 1px solid {translucent(colors.accent, 160)};
    border-radius: 6px;
}}
QLabel {{ background: transparent; }}
QLabel#title {{ color: {colors.accent}; }}
QLabel#message {{ color: {colors.text}; }}
QLabel#hint {{ color: {colors.dim}; }}
QLabel#key {{
    color: {colors.text};
    background-color: {translucent(colors.text, 22)};
    border: 1px solid {translucent(colors.accent, 130)};
    border-bottom-width: 2px;
    border-radius: 3px;
    padding: 0 5px;
}}
QLabel#problem {{ color: {colors.error}; }}
"""
