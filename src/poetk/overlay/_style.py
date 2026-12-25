"""How the overlay looks: style sheets for a theme, sizes and icons."""

from pathlib import Path

from poetk.theme import Theme, _mix, translucent


def _vertical_gradient(top: str, bottom: str) -> str:
    """A style sheet's gradient from ``top`` to ``bottom``."""
    return (
        f"qlineargradient(x1: 0, y1: 0, x2: 0, y2: 1, stop: 0 {top}, stop: 1 {bottom})"
    )


def _raised(theme: Theme, amount: float = 0.0) -> str:
    """The background of a button: the accent shines through at its top.

    A larger ``amount`` makes it brighter, e.g. under the mouse.
    """
    top = _mix(theme.background, theme.accent, 0.22 + amount)
    bottom = _mix(theme.background, theme.accent, 0.07 + amount / 2)
    return _vertical_gradient(top, bottom)


def _bright_text(theme: Theme) -> str:
    """Text on a button: between the text's color and the accent."""
    return _mix(theme.text, theme.accent, 0.3)


_SCROLL_BAR_WIDTH = 8
"""How wide a scroll bar is: a line with a bar on it."""
_SCROLL_BAR_GAP = 10
"""The space between a scroll bar and what it scrolls."""


def _scroll_bar_style(theme: Theme) -> str:
    """Scroll bars as a thin line along their length, with a gold bar on it.

    The scroll bar's margins place its parts; Qt counts the gap to what it
    scrolls into its width.
    """
    gap, width = _SCROLL_BAR_GAP, _SCROLL_BAR_WIDTH
    line = f"{gap + width // 2 - 1}px 0 {width // 2}px"  # Leaves one pixel.
    bar, wide_bar = f"{gap + 2}px 0 2px", f"{gap + 1}px 0 1px"
    return f"""
QScrollBar {{ background: transparent; border: none; margin: 0; }}
QScrollBar:vertical {{ width: {gap + width}px; }}
QScrollBar:horizontal {{ height: {gap + width}px; }}
QScrollBar::handle {{ background-color: {theme.accent}; border-radius: 1px; }}
QScrollBar::handle:vertical {{ margin: 0 2px 0 {gap + 2}px; min-height: 24px; }}
QScrollBar::handle:horizontal {{ margin: {bar}; min-width: 24px; }}
/* Under the mouse, or while dragged, the bar gets wider. */
QScrollBar::handle:hover, QScrollBar::handle:pressed {{ border-radius: 2px; }}
QScrollBar::handle:vertical:hover, QScrollBar::handle:vertical:pressed {{
    margin: 0 1px 0 {gap + 1}px;
}}
QScrollBar::handle:horizontal:hover, QScrollBar::handle:horizontal:pressed {{
    margin: {wide_bar};
}}
/* The track, above and below the bar, is a line. */
QScrollBar::add-page, QScrollBar::sub-page {{
    background-color: {translucent(theme.accent, 70)};
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    margin: 0 {width // 2}px 0 {gap + width // 2 - 1}px;
}}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    margin: {line};
}}
QScrollBar::add-line, QScrollBar::sub-line {{
    width: 0;
    height: 0;
    border: none;
    background: none;
}}
QAbstractScrollArea::corner {{ background: transparent; }}
"""


def _panel_style(
    theme: Theme, background_opacity: float = 1.0, *, interactive: bool = True
) -> str:
    """A panel and its widgets, like a page of an old tome.

    In passive mode, its border goes and its title fades, so that it gets
    less in the way of the game. Its size stays the same.
    """
    accent, text, dim = theme.accent, theme.text, theme.dim
    alpha = round(background_opacity * 255)
    background = translucent(theme.background, alpha)
    if interactive:
        top = translucent(_mix(theme.background, accent, 0.08), alpha)
        frame = f"""
    background: {_vertical_gradient(top, background)};
    border: 1px solid {translucent(accent, 180)};"""
        title = accent
    else:
        frame = f"""
    background-color: {background};
    border: 1px solid transparent;"""
        title = translucent(accent, 180)
    field = translucent(_mix(theme.background, "#000000", 0.4), 200)
    return f"""
QFrame#panel {{{frame}
    border-radius: 3px;
}}
QLabel, QCheckBox {{ color: {text}; }}
QLabel#title {{ color: {title}; }}
QLineEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background-color: {field};
    color: {text};
    border: 1px solid {translucent(accent, 90)};
    border-radius: 2px;
    padding: 2px 4px;
}}
QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus,
QComboBox:focus {{
    border-color: {accent};
}}
QLineEdit QToolButton {{ border-radius: 2px; }}
QLineEdit QToolButton:hover {{ background-color: {translucent(accent, 60)}; }}
QComboBox QAbstractItemView {{
    background-color: {theme.background};
    color: {text};
    selection-background-color: {translucent(accent, 90)};
}}
/* The headers of grouped lists: without this, the list's color hides theirs. */
QComboBox::item:disabled {{ color: {accent}; }}
QPushButton {{
    font-weight: bold;
    background: {_raised(theme)};
    color: {_bright_text(theme)};
    border: 1px solid {translucent(accent, 220)};
    border-radius: 2px;
    padding: 3px 12px;
}}
QPushButton:hover {{ background: {_raised(theme, 0.1)}; border-color: {accent}; }}
QPushButton:pressed, QPushButton:checked {{ background: {_raised(theme, 0.18)}; }}
QPushButton:disabled {{
    background: {translucent(accent, 15)};
    color: {translucent(accent, 90)};
    border-color: {translucent(accent, 60)};
}}
QTabWidget::pane {{
    border: 1px solid {translucent(accent, 76)};
    border-radius: 2px;
}}
QTabWidget > QStackedWidget > QWidget {{ background: transparent; }}
QTabBar::tab {{
    background: transparent;
    color: {dim};
    border: 1px solid transparent;
    border-radius: 2px;
    padding: 3px 12px;
}}
QTabBar::tab:hover {{ color: {text}; }}
QTabBar::tab:selected {{
    background: {_raised(theme)};
    color: {accent};
    border-color: {translucent(accent, 128)};
}}
QListWidget {{
    background: transparent;
    border: none;
    border-right: 1px solid {translucent(accent, 100)};
    color: {dim};
    selection-color: {accent};
    outline: 0;
}}
QListWidget::item {{
    padding: 6px 10px;
    border-radius: 2px;
}}
QListWidget::item:hover {{ background-color: {translucent(accent, 20)}; }}
QListWidget::item:selected {{
    background: {_raised(theme)};
    color: {accent};
}}
QStackedWidget > QWidget {{ background: transparent; }}
{_scroll_bar_style(theme)}"""


_PANEL_MENU_BUTTON_SIZE = 30
"""Width and height of the round buttons on the icon bar and in the panel
menu, in pixels."""


def _medallion_style(theme: Theme, *, main: bool = False) -> str:
    """A round button with a gold rim, like the options icon on the icon bar.

    The ``main`` one has a thicker rim.
    """
    accent = theme.accent
    rim = f"2px solid {accent}" if main else f"1px solid {translucent(accent, 180)}"
    return f"""
QPushButton {{
    background: {_medallion(theme)};
    color: {accent};
    border: {rim};
    border-radius: {_PANEL_MENU_BUTTON_SIZE // 2}px;
    padding: 0;
}}
QPushButton:hover {{ background: {_medallion(theme, 0.14)}; border-color: {accent}; }}
QPushButton:checked {{ background: {_medallion(theme, 0.3)}; }}
QPushButton:disabled {{
    color: {translucent(accent, 70)};
    border-color: {translucent(accent, 60)};
}}
"""


def _medallion(theme: Theme, amount: float = 0.0) -> str:
    """A medallion's face, lit from above; a larger ``amount`` is brighter."""
    light = _mix(theme.background, theme.accent, 0.2 + amount)
    dark = _mix(theme.background, "#000000", 0.35)
    return (
        "qradialgradient(cx: 0.5, cy: 0.35, radius: 0.65, fx: 0.5, fy: 0.35, "
        f"stop: 0 {light}, stop: 1 {dark})"
    )


def _options_button_style(theme: Theme) -> str:
    return _medallion_style(theme, main=True)


_OVERLAY_MARGIN = 16
"""Space between the screen's edges and what the overlay places, in pixels."""

_PANEL_MENU_HIDE_DELAY_MS = 300
"""Leaves time to move the mouse from a panel to its menu."""

_GAME_PANEL_WIDTH = 986 / 1600
"""How wide the game's inventory and stash are, for each pixel of its height.

Exiled Exchange 2 measured 986 pixels at a height of 1600.
"""

_TEMPORARY_PANEL_WIDTH = 460
"""How wide a temporary panel is, until the user resizes it, as in Exiled Exchange 2."""

_PANEL_MENU_GAP = 4


def _panel_menu_button_style(theme: Theme) -> str:
    return _medallion_style(theme)


def _dock_button_style(theme: Theme) -> str:
    """Buttons that restore minimized panels: an icon, or the panel's initials."""
    return _medallion_style(theme) + "QPushButton { font-weight: bold; }"


def _title_button_style(theme: Theme) -> str:
    return f"""
QPushButton {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 2px;
    padding: 0;
}}
QPushButton:hover {{ border-color: {translucent(theme.accent, 128)}; }}
"""


_TITLE_BUTTON_SIZE = 20
"""Width and height of the buttons in a panel's title bar, in pixels."""

_EMBLEM_SIZE = 24
"""Width and height of the medallion at the start of a panel's title."""

_PANEL_MARGIN = 10
"""Space between a panel's border and its content, the same on every side."""

_PANEL_SPACING = 6
"""Space between the widgets on a panel."""

_TITLE_MARGIN = 7
"""Space above a panel's title, and between it and the line under it, so
that the title is in the middle of its bar."""

_TITLE_GAP = _TITLE_MARGIN + 1 + _PANEL_MARGIN - _PANEL_SPACING
"""Space between a panel's title and its content: the title's margin, the
line, then as much as from the border, less the spacing the layout adds."""

_RING_INSET = 3
"""Between a panel's border and the thin ring inside it, in pixels."""

_CORNER_MARK = 7
"""How long the arms of the marks at a panel's corners are, in pixels."""

_PASSIVE_CORNER_MARK = 9
"""The same in passive mode, where the marks are all that's left of the frame."""

_ICONS = Path(__file__).parent.parent / "icons"

_HIDDEN_PANEL_OPACITY = 0.45
"""How panels that are hidden in passive mode look in interactive mode."""

_SHADOW_BELOW = 0.5
"""Below this background opacity, a shadow keeps a panel's text readable. It gets
stronger the fainter the background, so that it fades in instead of popping up."""

_SHADOW_BLUR = 6
"""How far a panel's shadow reaches around its text, in pixels."""
