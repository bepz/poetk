"""How the overlay looks: style sheets for a theme, sizes and icons."""

from pathlib import Path

from poetk.theme import Theme, translucent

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
QScrollBar::handle {{ background-color: {theme.accent}; border-radius: 2px; }}
QScrollBar::handle:vertical {{ margin: 0 2px 0 {gap + 2}px; min-height: 24px; }}
QScrollBar::handle:horizontal {{ margin: {bar}; min-width: 24px; }}
/* Under the mouse, or while dragged, the bar gets wider. */
QScrollBar::handle:hover, QScrollBar::handle:pressed {{ border-radius: 3px; }}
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


def _panel_style(theme: Theme, background_opacity: float = 1.0) -> str:
    accent, text, dim = theme.accent, theme.text, theme.dim
    background = translucent(theme.background, round(background_opacity * 255))
    return f"""
QFrame#panel {{
    background-color: {background};
    border: 1px solid {translucent(accent, 160)};
    border-radius: 4px;
}}
QLabel, QCheckBox {{ color: {text}; }}
QLabel#title {{ color: {accent}; font-weight: bold; }}
QLineEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background-color: rgba(0, 0, 0, 160);
    color: {text};
    border: 1px solid {translucent(accent, 100)};
    border-radius: 3px;
    padding: 2px 4px;
}}
QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus,
QComboBox:focus {{
    border-color: {accent};
}}
QLineEdit QToolButton {{ border-radius: 3px; }}
QLineEdit QToolButton:hover {{ background-color: {translucent(accent, 60)}; }}
QCheckBox::indicator {{
    width: 12px;
    height: 12px;
    background-color: rgba(0, 0, 0, 160);
    border: 1px solid {translucent(accent, 160)};
    border-radius: 3px;
}}
QCheckBox::indicator:checked {{ background-color: {accent}; }}
QComboBox QAbstractItemView {{
    background-color: {theme.background};
    color: {text};
    selection-background-color: {translucent(accent, 90)};
}}
/* The headers of grouped lists: without this, the list's color hides theirs. */
QComboBox::item:disabled {{ color: {accent}; }}
QPushButton {{
    background-color: {translucent(accent, 40)};
    color: {accent};
    border: 1px solid {translucent(accent, 160)};
    border-radius: 3px;
    padding: 4px 12px;
}}
QPushButton:hover {{ background-color: {translucent(accent, 80)}; }}
QPushButton:disabled {{
    background-color: {translucent(accent, 15)};
    color: {translucent(accent, 70)};
    border-color: {translucent(accent, 60)};
}}
QTabWidget::pane {{
    border: 1px solid {translucent(accent, 100)};
    border-radius: 3px;
}}
QTabWidget > QStackedWidget > QWidget {{ background: transparent; }}
QTabBar::tab {{
    background: transparent;
    color: {dim};
    padding: 4px 12px;
}}
QTabBar::tab:selected {{
    background-color: {translucent(accent, 40)};
    color: {accent};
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
    border-radius: 3px;
}}
QListWidget::item:hover {{ background-color: {translucent(accent, 20)}; }}
QListWidget::item:selected {{
    background-color: {translucent(accent, 40)};
    color: {accent};
}}
QStackedWidget > QWidget {{ background: transparent; }}
{_scroll_bar_style(theme)}"""


def _options_button_style(theme: Theme) -> str:
    return f"""
QPushButton {{
    background-color: {translucent(theme.background, 200)};
    color: {theme.accent};
    border: 1px solid {translucent(theme.accent, 160)};
    border-radius: 4px;
    font-size: 18px;
    padding: 2px 6px;
}}
"""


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
    return (
        _options_button_style(theme)
        + f"""
QPushButton:disabled {{ color: {translucent(theme.accent, 70)}; }}
QPushButton:checked {{ background-color: {translucent(theme.accent, 90)}; }}
QPushButton {{ padding: 0; }}
"""
    )


_PANEL_MENU_BUTTON_SIZE = 30
"""Width and height of the square buttons in the panel menu, in pixels."""


def _dock_button_style(theme: Theme) -> str:
    """Buttons that restore minimized panels: an icon, or the panel's initials."""
    return (
        _panel_menu_button_style(theme)
        + "QPushButton { font-size: 12px; font-weight: bold; }"
    )


def _title_button_style(theme: Theme) -> str:
    return f"""
QPushButton {{
    background: transparent;
    border: none;
    border-radius: 3px;
    padding: 0;
}}
QPushButton:hover {{ background-color: {translucent(theme.accent, 60)}; }}
"""


_TITLE_BUTTON_SIZE = 20
"""Width and height of the buttons in a panel's title bar, in pixels."""

_ICONS = Path(__file__).parent.parent / "icons"

_HIDDEN_PANEL_OPACITY = 0.45
"""How panels that are hidden in passive mode look in interactive mode."""

_SHADOW_BELOW = 0.5
"""Below this background opacity, a shadow keeps a panel's text readable. It gets
stronger the fainter the background, so that it fades in instead of popping up."""

_SHADOW_BLUR = 6
"""How far a panel's shadow reaches around its text, in pixels."""
