"""How the overlay looks: style sheets, sizes and icons."""

from pathlib import Path

_PANEL_STYLE = """
QFrame#panel {
    background-color: rgba(20, 20, 20, 200);
    border: 1px solid rgba(200, 170, 110, 160);
    border-radius: 4px;
}
QLabel, QCheckBox { color: #e6e1d6; }
QLabel#title { color: #c8aa6e; font-weight: bold; }
QLineEdit, QPlainTextEdit, QSpinBox, QDoubleSpinBox, QComboBox {
    background-color: rgba(0, 0, 0, 160);
    color: #e6e1d6;
    border: 1px solid rgba(200, 170, 110, 100);
    border-radius: 3px;
    padding: 2px 4px;
}
QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus,
QComboBox:focus {
    border-color: #c8aa6e;
}
QCheckBox::indicator {
    width: 12px;
    height: 12px;
    background-color: rgba(0, 0, 0, 160);
    border: 1px solid rgba(200, 170, 110, 160);
    border-radius: 3px;
}
QCheckBox::indicator:checked { background-color: #c8aa6e; }
QComboBox QAbstractItemView {
    background-color: #141414;
    color: #e6e1d6;
    selection-background-color: rgba(200, 170, 110, 90);
}
QPushButton {
    background-color: rgba(200, 170, 110, 40);
    color: #c8aa6e;
    border: 1px solid rgba(200, 170, 110, 160);
    border-radius: 3px;
    padding: 4px 12px;
}
QPushButton:hover { background-color: rgba(200, 170, 110, 80); }
QPushButton:disabled {
    background-color: rgba(200, 170, 110, 15);
    color: rgba(200, 170, 110, 70);
    border-color: rgba(200, 170, 110, 60);
}
QTabWidget::pane {
    border: 1px solid rgba(200, 170, 110, 100);
    border-radius: 3px;
}
QTabWidget > QStackedWidget > QWidget { background: transparent; }
QTabBar::tab {
    background: transparent;
    color: #a09a8c;
    padding: 4px 12px;
}
QTabBar::tab:selected {
    background-color: rgba(200, 170, 110, 40);
    color: #c8aa6e;
}
QListWidget {
    background: transparent;
    border: none;
    border-right: 1px solid rgba(200, 170, 110, 100);
    color: #a09a8c;
    selection-color: #c8aa6e;
    outline: 0;
}
QListWidget::item {
    padding: 6px 10px;
    border-radius: 3px;
}
QListWidget::item:hover { background-color: rgba(200, 170, 110, 20); }
QListWidget::item:selected {
    background-color: rgba(200, 170, 110, 40);
    color: #c8aa6e;
}
QStackedWidget > QWidget { background: transparent; }
"""

_OPTIONS_BUTTON_STYLE = """
QPushButton {
    background-color: rgba(20, 20, 20, 200);
    color: #c8aa6e;
    border: 1px solid rgba(200, 170, 110, 160);
    border-radius: 4px;
    font-size: 18px;
    padding: 2px 6px;
}
"""

_PANEL_MENU_HIDE_DELAY_MS = 300
"""Leaves time to move the mouse from a panel to its menu."""

_PANEL_MENU_GAP = 4

_PANEL_MENU_BUTTON_STYLE = (
    _OPTIONS_BUTTON_STYLE
    + """
QPushButton:disabled { color: rgba(200, 170, 110, 70); }
QPushButton:checked { background-color: rgba(200, 170, 110, 90); }
QPushButton { padding: 0; }
"""
)

_PANEL_MENU_BUTTON_SIZE = 30
"""Width and height of the square buttons in the panel menu, in pixels."""

_DOCK_BUTTON_STYLE = (
    _PANEL_MENU_BUTTON_STYLE + "QPushButton { font-size: 12px; font-weight: bold; }"
)
"""Buttons that restore minimized panels: an icon, or the panel's initials."""

_TITLE_BUTTON_STYLE = """
QPushButton {
    background: transparent;
    border: none;
    border-radius: 3px;
    padding: 0;
}
QPushButton:hover { background-color: rgba(200, 170, 110, 60); }
"""

_TITLE_BUTTON_SIZE = 20
"""Width and height of the buttons in a panel's title bar, in pixels."""

_ICONS = Path(__file__).parent.parent / "icons"

_HIDDEN_PANEL_OPACITY = 0.45
"""How panels that are hidden in passive mode look in interactive mode."""
