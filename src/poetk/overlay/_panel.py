"""A region of the overlay that belongs to one tool."""

import re
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import override

from PySide6.QtCore import QEvent, QObject, QPoint, QSize, Qt
from PySide6.QtGui import QColor, QMouseEvent
from PySide6.QtWidgets import (
    QBoxLayout,
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsEffect,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLayout,
    QPushButton,
    QSizePolicy,
    QSpacerItem,
    QVBoxLayout,
    QWidget,
)

from poetk import theme
from poetk.overlay._style import (
    _HIDDEN_PANEL_OPACITY,
    _ICONS,
    _SHADOW_BELOW,
    _SHADOW_BLUR,
    _TITLE_BUTTON_SIZE,
    _panel_style,
    _title_button_style,
)
from poetk.theme import ICON_SIZE


class _Filler(QSpacerItem):
    """Takes the height of a resized panel that none of its widgets wants.

    Qt gives the height of a panel the user made larger to the widgets that
    may grow, like a text view. Without such a widget, it would share the
    height among all widgets, the title too, which would drift apart. Below
    them, the filler takes it instead.
    """

    def __init__(self, layout: QBoxLayout) -> None:
        """Fill the space below the widgets of ``layout``, where it's added."""
        super().__init__(0, 0, QSizePolicy.Policy.Minimum, QSizePolicy.Policy.Expanding)
        self._layout = layout

    @override
    def expandingDirections(self) -> Qt.Orientation:
        """Grow only if no widget in the layout grows in height."""
        items = (self._layout.itemAt(index) for index in range(self._layout.count()))
        widgets_grow = any(
            item is not None
            and item is not self
            and item.expandingDirections() & Qt.Orientation.Vertical
            for item in items
        )
        return Qt.Orientation(0) if widgets_grow else Qt.Orientation.Vertical


class _TitleBar(QLabel):
    """A panel's title. Dragging it with the left mouse button moves the panel."""

    def __init__(
        self,
        title: str,
        frame: QFrame,
        on_drag_started: Callable[[], None],
        on_drag_finished: Callable[[bool], None],
        *,
        movable: bool = True,
    ) -> None:
        super().__init__(title)
        self.setObjectName("title")
        self._movable = movable
        if movable:
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        self._frame = frame
        self._on_drag_started = on_drag_started
        self._on_drag_finished = on_drag_finished
        self._grab_point: QPoint | None = None
        """Where in the frame the user grabbed it, while dragging."""

    @override
    def mousePressEvent(self, ev: QMouseEvent) -> None:
        if self._movable and ev.button() == Qt.MouseButton.LeftButton:
            self._grab_point = self.mapTo(self._frame, ev.position().toPoint())
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self._on_drag_started()
            self._frame.raise_()

    @override
    def mouseMoveEvent(self, ev: QMouseEvent) -> None:
        overlay = self._frame.parentWidget()
        if self._grab_point is None or overlay is None:
            return
        cursor = overlay.mapFromGlobal(ev.globalPosition().toPoint())
        self._frame.move(_keep_inside(cursor - self._grab_point, self._frame, overlay))

    @override
    def mouseReleaseEvent(self, ev: QMouseEvent) -> None:
        if ev.button() == Qt.MouseButton.LeftButton and self._grab_point is not None:
            self._grab_point = None
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            released_at = self.mapTo(self._frame, ev.position().toPoint())
            self._on_drag_finished(self._frame.rect().contains(released_at))


def _space_taken(widget: QWidget) -> QSize:
    """The space ``widget`` takes from the others on its panel.

    That is its width if it sits beside them, else its height, with spacing.
    """
    size = widget.sizeHint().expandedTo(widget.minimumSize())
    size = size.boundedTo(widget.maximumSize())
    parent = widget.parentWidget()
    layout = parent.layout() if parent is not None else None
    spacing = max(layout.spacing(), 0) if layout is not None else 0
    beside = isinstance(layout, QBoxLayout) and layout.direction() in (
        QBoxLayout.Direction.LeftToRight,
        QBoxLayout.Direction.RightToLeft,
    )
    if beside:
        return QSize(size.width() + spacing, 0)
    return QSize(0, size.height() + spacing)


def _title_button(icon: str, tooltip: str) -> QPushButton:
    button = QPushButton(theme.icon(_ICONS / icon), "")
    button.setIconSize(ICON_SIZE)
    button.setFixedSize(_TITLE_BUTTON_SIZE, _TITLE_BUTTON_SIZE)
    button.setToolTip(tooltip)
    theme.style(button, _title_button_style)
    return button


def _keep_inside(position: QPoint, widget: QWidget, area: QWidget) -> QPoint:
    """Limit ``position`` so that ``widget`` stays fully inside ``area``.

    A widget larger than ``area`` keeps its top left corner inside, where a
    panel has its title to drag it by.
    """
    x = max(min(position.x(), area.width() - widget.width()), 0)
    y = max(min(position.y(), area.height() - widget.height()), 0)
    return QPoint(x, y)


class _ResizeWatcher(QObject):
    """Calls a function whenever a watched widget changes its size."""

    def __init__(self, parent: QObject) -> None:
        super().__init__(parent)
        self._handlers: dict[QObject, Callable[[], None]] = {}

    def watch(self, widget: QWidget, on_resized: Callable[[], None]) -> None:
        """Call ``on_resized`` whenever ``widget`` changes its size."""
        self._handlers[widget] = on_resized
        widget.installEventFilter(self)

    def forget(self, widget: QWidget) -> None:
        """Stop watching ``widget``."""
        widget.removeEventFilter(self)
        del self._handlers[widget]

    @override
    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() == QEvent.Type.Resize:
            self._handlers[watched]()
        return False


class OverlayPanel:
    """A region of the overlay that belongs to one tool.

    The user can move the panel by dragging its title in interactive mode, unless
    it is temporary.
    Buttons at the right of the title minimize the panel and, if the panel
    has a close handler, close it; they show in interactive mode only.
    """

    def __init__(
        self,
        title: str,
        panel_id: str | None = None,
        on_drag_started: Callable[[OverlayPanel], None] = lambda panel: None,
        on_drag_finished: Callable[[OverlayPanel, bool], None] = lambda panel, over: (
            None
        ),
        *,
        on_demand: bool = False,
        temporary: bool = False,
        on_minimize: Callable[[OverlayPanel], None] | None = None,
        on_changed: Callable[[OverlayPanel], None] = lambda panel: None,
    ) -> None:
        """Create a panel. Use `Overlay.add_panel` instead of calling this.

        Args:
            title: Shown at the top of the panel.
            panel_id: Identifies the panel, e.g. to remember where the user
                moved it. Defaults to the title.
            on_drag_started: Called with the panel when the user starts dragging it.
            on_drag_finished: Called with the panel when the user drops it, and
                whether the mouse is still over the panel.
            on_demand: Whether the panel is only shown while opened, see
                `Overlay.open_panel`.
            temporary: Whether the panel is only shown while opened, alone and in
                a place of its own, see `Overlay.add_panel`.
            on_minimize: Called with the panel when the user clicks its
                minimize button. Without it, the panel has none.
            on_changed: Called with the panel when its title or icon changes.
        """
        self._title = title
        self.id = panel_id or title
        self.on_demand = on_demand
        self.temporary = temporary
        self._icon: Path | None = None
        self._on_changed = on_changed
        self.frame = QFrame()
        self.frame.setObjectName("panel")
        self._background_opacity = 1.0
        self._faded = False
        theme.style(
            self.frame, lambda colors: _panel_style(colors, self._background_opacity)
        )
        self._layout = QVBoxLayout(self.frame)
        self._title_bar = _TitleBar(
            title,
            self.frame,
            on_drag_started=lambda: on_drag_started(self),
            on_drag_finished=lambda over: on_drag_finished(self, over),
            movable=not temporary,
        )
        self.minimize_button = _title_button("minimize.svg", "Minimize")
        self._minimizable = on_minimize is not None
        if on_minimize is not None:
            self.minimize_button.clicked.connect(lambda: on_minimize(self))
        self.close_button = _title_button("close.svg", "Close")
        self.close_button.clicked.connect(lambda: self._close())
        self._close_handler: Callable[[], None] | None = None
        title_row = QWidget()
        row = QHBoxLayout(title_row)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(2)
        row.addWidget(self._title_bar, stretch=1)
        row.addWidget(self.minimize_button)
        row.addWidget(self.close_button)
        self._layout.addWidget(title_row)
        self._layout.addItem(_Filler(self._layout))
        self._widgets: list[QWidget] = []
        self._size: QSize | None = None
        """The size the user gave the panel, if they resized it."""
        self._interactive = False
        self._interactive_only: list[QWidget] = []
        self._show_title_buttons()

    @property
    def title(self) -> str:
        """Shown at the top of the panel. Changing it keeps the panel's `id`."""
        return self._title

    @title.setter
    def title(self, title: str) -> None:
        self._title = title
        self._title_bar.setText(title)
        self._on_changed(self)

    @property
    def icon(self) -> Path | None:
        """An image file, shown on the button that restores the minimized panel.

        Without an icon, the button shows the `initials` of the title.
        """
        return self._icon

    @icon.setter
    def icon(self, icon: Path | None) -> None:
        self._icon = icon
        self._on_changed(self)

    @property
    def initials(self) -> str:
        """The first letters of the title's first two words: NE for Notes editor."""
        words = re.findall(r"[^\W_]+", self.title)
        return "".join(word[0] for word in words[:2]).upper()

    @property
    def close_handler(self) -> Callable[[], None] | None:
        """Called by a close button in the title, which shows only if set."""
        return self._close_handler

    @close_handler.setter
    def close_handler(self, handler: Callable[[], None] | None) -> None:
        self._close_handler = handler
        self._show_title_buttons()

    def _close(self) -> None:
        assert self._close_handler is not None  # The button shows only with one.
        self._close_handler()

    def _show_title_buttons(self) -> None:
        """Show the title's buttons that the panel has, in interactive mode."""
        for button, wanted in (
            (self.minimize_button, self._minimizable),
            (self.close_button, self._close_handler is not None),
        ):
            # Keep their space in passive mode, so the panel keeps its size.
            size_policy = button.sizePolicy()
            size_policy.setRetainSizeWhenHidden(wanted)
            button.setSizePolicy(size_policy)
            button.setVisible(wanted and self._interactive)

    @property
    def minimum_size(self) -> QSize:
        """The smallest size that still fits the panel's content."""
        return self._layout.totalMinimumSize()

    def _fit_size(self) -> None:
        """Make the panel as large as its content, or as the user made it.

        Widgets that may grow, like a text view, fill a panel the user made
        larger, but don't stretch a panel that keeps its own size.
        """
        if self._size is not None:
            self._use_chosen_size()
            return
        # Nothing else resizes the panel when its content changes, so let its
        # own layout do that.
        self._layout.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)
        self.frame.adjustSize()

    @property
    def faded(self) -> bool:
        """Whether the panel shows faded, as the overlay does with hidden panels."""
        return self._faded

    @faded.setter
    def faded(self, faded: bool) -> None:
        if faded != self._faded:
            self._faded = faded
            self._update_effect()

    @property
    def background_opacity(self) -> float:
        """How opaque the panel's background is, from 0 (none) to 1.

        Its text, icons and border always show in full. With a faint
        background, they get a shadow to stay readable over the game.
        """
        return self._background_opacity

    @background_opacity.setter
    def background_opacity(self, opacity: float) -> None:
        if opacity != self._background_opacity:
            self._background_opacity = opacity
            self.frame.setStyleSheet(_panel_style(theme.current(), opacity))
            self._update_effect()

    @property
    def shadow(self) -> float:
        """How strong the shadow of the panel's text is, from 0 (none) to 1."""
        return max(0.0, 1 - self._background_opacity / _SHADOW_BELOW)

    def _update_effect(self) -> None:
        # A widget has only one effect, and a faded panel needs no shadow.
        effect: QGraphicsEffect
        if self._faded:
            effect = QGraphicsOpacityEffect(self.frame)
            effect.setOpacity(_HIDDEN_PANEL_OPACITY)
        elif self.shadow > 0:
            effect = QGraphicsDropShadowEffect(self.frame)
            effect.setOffset(0, 0)
            effect.setBlurRadius(_SHADOW_BLUR)
            effect.setColor(QColor(0, 0, 0, round(self.shadow * 255)))
        else:
            # None at all. Qt's type hints don't allow to set None.
            effect = QGraphicsOpacityEffect(self.frame)
            effect.setEnabled(False)
        self.frame.setGraphicsEffect(effect)

    def _use_chosen_size(self) -> None:
        assert self._size is not None
        size = self._size
        if not self.interactive:
            # Give back the space of what only shows in interactive mode, as a
            # panel that keeps its own size does.
            for widget in self._interactive_only:
                size = size - _space_taken(widget)
        self._layout.setSizeConstraint(QLayout.SizeConstraint.SetDefaultConstraint)
        self.frame.setFixedSize(size.expandedTo(self.minimum_size))

    def set_interactive_only(self, widget: QWidget) -> None:
        """Show ``widget``, which is on this panel, only in interactive mode."""
        self._interactive_only.append(widget)
        widget.setVisible(self._interactive)
        self._fit_size()

    @property
    def interactive(self) -> bool:
        """Whether the panel shows as in interactive mode; the overlay sets it."""
        return self._interactive

    @interactive.setter
    def interactive(self, interactive: bool) -> None:
        self._interactive = interactive
        self._show_title_buttons()
        for widget in self._interactive_only:
            widget.setVisible(interactive)

    @property
    def widgets(self) -> Sequence[QWidget]:
        """The widgets on this panel, in the order they were added."""
        return list(self._widgets)

    def add_label(self, text: str = "") -> QLabel:
        """Add a text label to the panel and return it for later updates."""
        label = QLabel(text)
        self.add_widget(label)
        return label

    def add_widget(self, widget: QWidget) -> None:
        """Add any Qt widget to the panel."""
        # Before the filler, which stays last.
        self._layout.insertWidget(self._layout.count() - 1, widget)
        self._widgets.append(widget)

    def clear(self) -> None:
        """Remove all widgets from the panel."""
        for widget in self._widgets:
            widget.deleteLater()
        self._widgets.clear()
