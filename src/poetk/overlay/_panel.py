"""A region of the overlay that belongs to one tool."""

from collections.abc import Callable, Sequence
from typing import override

from PySide6.QtCore import QPoint, QSize, Qt
from PySide6.QtGui import (
    QMouseEvent,
)
from PySide6.QtWidgets import (
    QBoxLayout,
    QFrame,
    QGraphicsOpacityEffect,
    QLabel,
    QLayout,
    QVBoxLayout,
    QWidget,
)

from poetk.overlay._style import _HIDDEN_PANEL_OPACITY, _PANEL_STYLE


class _TitleBar(QLabel):
    """A panel's title. Dragging it with the left mouse button moves the panel."""

    def __init__(
        self,
        title: str,
        frame: QFrame,
        on_drag_started: Callable[[], None],
        on_drag_finished: Callable[[bool], None],
    ) -> None:
        super().__init__(title)
        self.setObjectName("title")
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self._frame = frame
        self._on_drag_started = on_drag_started
        self._on_drag_finished = on_drag_finished
        self._grab_point: QPoint | None = None
        """Where in the frame the user grabbed it, while dragging."""

    @override
    def mousePressEvent(self, ev: QMouseEvent) -> None:
        if ev.button() == Qt.MouseButton.LeftButton:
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


def _keep_inside(position: QPoint, widget: QWidget, area: QWidget) -> QPoint:
    """Limit ``position`` so that ``widget`` stays fully inside ``area``."""
    x = min(max(position.x(), 0), area.width() - widget.width())
    y = min(max(position.y(), 0), area.height() - widget.height())
    return QPoint(x, y)


class OverlayPanel:
    """A region of the overlay that belongs to one tool.

    The user can move the panel by dragging its title in interactive mode.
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
        """
        self.title = title
        self.id = panel_id or title
        self.on_demand = on_demand
        self.frame = QFrame()
        self.frame.setObjectName("panel")
        self.frame.setStyleSheet(_PANEL_STYLE)
        self._fade = QGraphicsOpacityEffect(self.frame)
        self._fade.setOpacity(_HIDDEN_PANEL_OPACITY)
        self._fade.setEnabled(False)
        self.frame.setGraphicsEffect(self._fade)
        self._layout = QVBoxLayout(self.frame)
        self._title_bar = _TitleBar(
            title,
            self.frame,
            on_drag_started=lambda: on_drag_started(self),
            on_drag_finished=lambda over: on_drag_finished(self, over),
        )
        self._layout.addWidget(self._title_bar)
        self._widgets: list[QWidget] = []
        self._size: QSize | None = None
        """The size the user gave the panel, if they resized it."""
        self._interactive = False
        self._interactive_only: list[QWidget] = []

    def set_title(self, title: str) -> None:
        """Show ``title`` at the top of the panel. The panel's `id` stays the same."""
        self.title = title
        self._title_bar.setText(title)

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

    def _set_faded(self, faded: bool) -> None:
        self._fade.setEnabled(faded)

    def _use_chosen_size(self) -> None:
        assert self._size is not None
        size = self._size
        if not self._interactive:
            # Give back the space of what only shows in interactive mode, as a
            # panel that keeps its own size does.
            for widget in self._interactive_only:
                size = size - _space_taken(widget)
        self._layout.setSizeConstraint(QLayout.SizeConstraint.SetDefaultConstraint)
        self.frame.setFixedSize(size.expandedTo(self.minimum_size()))

    def set_interactive_only(self, widget: QWidget) -> None:
        """Show ``widget``, which is on this panel, only in interactive mode."""
        self._interactive_only.append(widget)
        widget.setVisible(self._interactive)
        self._fit_size()

    def _set_interactive(self, interactive: bool) -> None:
        self._interactive = interactive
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
        self._layout.addWidget(widget)
        self._widgets.append(widget)

    def clear(self) -> None:
        """Remove all widgets from the panel."""
        for widget in self._widgets:
            widget.deleteLater()
        self._widgets.clear()
