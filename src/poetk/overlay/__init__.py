"""The in-game overlay and the panels tools place on it."""

from collections.abc import Callable, Iterable, Mapping, Sequence, Set
from enum import Enum, auto

from PySide6.QtCore import QPoint, QSize, Qt
from PySide6.QtGui import QCursor, QScreen
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLayout,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from poetk import theme
from poetk._handlers import Handlers
from poetk.overlay._bar import IconBarDirection, _IconBar
from poetk.overlay._menu import _PanelMenu
from poetk.overlay._panel import OverlayPanel, _keep_inside, _ResizeWatcher
from poetk.overlay._style import (
    _GAME_PANEL_WIDTH,
    _OVERLAY_MARGIN,
    _PANEL_MENU_BUTTON_SIZE,
    _PANEL_MENU_GAP,
    _TEMPORARY_PANEL_WIDTH,
    _dock_button_style,
)
from poetk.overlay._window import _OverlayWindow, _set_click_through
from poetk.radial_menu import RadialItem, RadialMenu
from poetk.theme import ICON_SIZE

__all__ = [
    "IconBarDirection",
    "Overlay",
    "OverlayMode",
    "OverlayPanel",
    "PanelOptions",
    "Position",
    "Size",
]

type Position = tuple[int, int]
"""A point on the overlay, as ``(x, y)`` in pixels from its top left corner."""

type Size = tuple[int, int]
"""A panel's size, as ``(width, height)`` in pixels."""


class OverlayMode(Enum):
    """How the overlay handles user input."""

    PASSIVE = auto()
    """Visible, but all input goes to the game."""

    INTERACTIVE = auto()
    """The user can interact with the overlay."""


type PanelOptions = Callable[[OverlayPanel], Callable[[], None] | None]
"""Finds the function that opens a panel's options, see `Overlay.panel_options`."""


class Overlay:
    """The transparent window above the game that holds the tools' panels.

    The overlay covers a `screen` and starts in passive mode. In
    interactive mode, clicking anywhere outside the panels returns to passive
    mode. It is only visible while the game has focus, see `game_focused`.

    In interactive mode, the icon bar shows the options icon. The user can
    minimize a panel with the button in its title. It is then hidden in both
    modes, and a button in the icon bar brings it back. The user can move the
    icon bar by its grip, and turn it with the menu that shows next to it.

    A temporary panel shows alone, while the overlay is interactive, see
    `add_panel`.
    """

    def __init__(self) -> None:
        """Create the overlay window. Call `show` to display it."""
        self.window = _OverlayWindow(
            on_background_clicked=self._return_to_passive,
            on_resized=self._fit_to_screen,
        )
        self.window.setWindowTitle("poetk overlay")
        self.window.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.window.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )

        self._bar = _IconBar(
            self.window, self._icon_bar_moving, self._report_icon_bar_moved
        )
        self._bar.hide()
        self._options_button = self._bar.options_button

        self._panel_column = QVBoxLayout()
        self._panel_column.addStretch()

        self._options_panel = OverlayPanel(
            "Options", "options", self._start_drag, self._finish_drag, on_demand=True
        )
        self._options_panel.close_handler = self.hide_options
        self._on_demand_column = QVBoxLayout()
        self._on_demand_column.addStretch()
        self._options_panel.frame.setSizePolicy(
            QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Maximum
        )
        self._options_panel.frame.hide()

        layout = QVBoxLayout(self.window)
        layout.setContentsMargins(
            _OVERLAY_MARGIN, _OVERLAY_MARGIN, _OVERLAY_MARGIN, _OVERLAY_MARGIN
        )
        # Panels that need more room than the screen has, e.g. many open ones
        # on a small screen, mustn't grow the window past the screen and its
        # icon bar with it.
        layout.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)
        # The icon bar's place by default. Panels stay below it, also when the
        # user moves the bar, so that they don't move with it.
        layout.addSpacing(_PANEL_MENU_BUTTON_SIZE)
        self._content = QHBoxLayout()
        self._content.addLayout(self._panel_column)
        self._content.addStretch()
        self._content.addLayout(self._on_demand_column)
        self._content.addWidget(
            self._options_panel.frame, alignment=Qt.AlignmentFlag.AlignTop
        )
        layout.addLayout(self._content, stretch=1)

        self._passive_background_opacity = 1.0
        self._interactive_background_opacity = 1.0
        self._shown = False
        self._game_focused = True
        self._mode = OverlayMode.PASSIVE
        self._mode_handlers = Handlers[OverlayMode]()
        self._focus_handlers = Handlers[bool]()
        self._menu_closed_handlers = Handlers[()]()
        self._layers: list[QWidget] = []
        self._cover: QWidget | None = None
        self._panels: list[OverlayPanel] = []
        self._open_panels: set[OverlayPanel] = set()
        self._temporary: OverlayPanel | None = None
        """The temporary panel that is open, if one is."""
        self._next_to_inventory = False
        """Whether `_temporary` is next to the game's inventory, else its stash."""
        self._interactive_only: set[OverlayPanel] = set()
        self._options_open = False
        self._panel_options: PanelOptions = lambda panel: None
        self._positions: dict[str, QPoint] = {}
        self._position_handlers = Handlers[Mapping[str, Position]]()
        self._sizes: dict[str, QSize] = {}
        self._size_handlers = Handlers[Mapping[str, Size]]()
        self._resize_start: QSize | None = None
        self._hidden_when_passive: set[str] = set()
        self._visibility_handlers = Handlers[Set[str]]()
        self._minimized: set[str] = set()
        self._minimize_handlers = Handlers[Set[str]]()
        self._icon_bar_handlers = Handlers[()]()
        self._panel_menu = _PanelMenu(self)
        self._panel_menu.watch(self._options_panel)
        self._resize_watcher = _ResizeWatcher(self.window)
        self._watch_size(self._options_panel)
        _set_click_through(self.window, True)

    def show(self) -> None:
        """Show the overlay over its whole `screen` while the game has focus."""
        self._shown = True
        self._fit_to_screen()
        self._update_visibility()

    @property
    def screen(self) -> QScreen:
        """The screen the overlay covers, at first the primary one.

        The overlay follows changes of the screen's size, e.g. of its
        resolution. If the screen is removed, it moves to the primary one.
        """
        return self.window.covered_screen

    @screen.setter
    def screen(self, screen: QScreen) -> None:
        self.window.covered_screen = screen

    def _fit_to_screen(self) -> None:
        self._bar.place()
        for panel in self._all_panels():
            # The screen may be smaller than when the panel was moved or resized.
            self._apply_size(panel)
            self._place(panel)
        for layer in self._layers:
            layer.setGeometry(self.window.rect())
        if self._cover is not None:
            self._cover.setGeometry(self.window.rect())

    @property
    def game_focused(self) -> bool:
        """Whether the game has focus. The overlay is hidden while it doesn't.

        Losing focus also returns the overlay to passive mode.
        """
        return self._game_focused

    @game_focused.setter
    def game_focused(self, focused: bool) -> None:
        changed = focused != self._game_focused
        self._game_focused = focused
        if not focused:
            self.mode = OverlayMode.PASSIVE
        self._update_visibility()
        if changed:
            self._focus_handlers.call(focused)

    def on_game_focus_changed(
        self, handler: Callable[[bool], None]
    ) -> Callable[[], None]:
        """Call ``handler`` with `game_focused` whenever it changes.

        Returns:
            A function that removes the handler again.
        """
        return self._focus_handlers.add(handler)

    def _update_visibility(self) -> None:
        self.window.setVisible(self._shown and self._game_focused)

    @property
    def passive_background_opacity(self) -> float:
        """How opaque the panels' backgrounds are in passive mode, from 0 to 1.

        Their text, icons and borders always show in full, see
        `OverlayPanel.background_opacity`.
        """
        return self._passive_background_opacity

    @passive_background_opacity.setter
    def passive_background_opacity(self, opacity: float) -> None:
        self._passive_background_opacity = opacity
        self._update_backgrounds()

    @property
    def interactive_background_opacity(self) -> float:
        """How opaque the panels' backgrounds are in interactive mode, from 0 to 1.

        This includes a temporary panel, which makes the overlay interactive.
        The options always have an opaque background.
        """
        return self._interactive_background_opacity

    @interactive_background_opacity.setter
    def interactive_background_opacity(self, opacity: float) -> None:
        self._interactive_background_opacity = opacity
        self._update_backgrounds()

    def on_options_requested(self, handler: Callable[[], None]) -> None:
        """Call ``handler`` when the user clicks the options icon."""
        # Qt would pass the button's checked state to a handler with a default
        # argument, such as `Application.open_options`.
        self._options_button.clicked.connect(lambda: handler())

    @property
    def options_visible(self) -> bool:
        """Whether the options panel is shown."""
        return not self._options_panel.frame.isHidden()

    def show_options(self, widget: QWidget) -> None:
        """Show ``widget`` in the options panel next to the options icon.

        A different widget shown before is removed and deleted. The panel
        stays open until `hide_options`, but is hidden while the overlay is
        passive.
        """
        if widget not in self._options_panel.widgets:
            self._options_panel.clear()
            self._options_panel.add_widget(widget)
        self._options_open = True
        if self._temporary is not None:
            # The options belong to the overlay with all its panels.
            self._close_temporary()
            self._show_mode()
        self._update_options_visibility()
        self._place(self._options_panel)  # Next to the options icon, by its size.

    def hide_options(self) -> None:
        """Close the options panel."""
        if self._panel_menu.panel is self._options_panel:
            self._panel_menu.close_menu()
        self._options_open = False
        self._update_options_visibility()

    def _update_options_visibility(self) -> None:
        interactive = self._mode is OverlayMode.INTERACTIVE
        self._options_panel.interactive = interactive
        alone = self._temporary is not None
        self._options_panel.frame.setVisible(
            self._options_open and interactive and not alone
        )
        self._update_backgrounds()

    def _update_backgrounds(self) -> None:
        for panel in self._panels:
            panel.background_opacity = self._background_opacity()

    def _background_opacity(self) -> float:
        """How opaque the panels' backgrounds are in the current mode."""
        if self._mode is OverlayMode.INTERACTIVE:
            return self._interactive_background_opacity
        return self._passive_background_opacity

    @property
    def mode(self) -> OverlayMode:
        """The current interaction mode.

        Setting it switches modes and notifies mode change handlers.
        Interactive mode is only possible while the game has focus, because the
        overlay is hidden otherwise.
        """
        return self._mode

    @mode.setter
    def mode(self, mode: OverlayMode) -> None:
        if mode is self._mode:
            return
        if mode is OverlayMode.INTERACTIVE and not self._game_focused:
            return

        self._mode = mode
        interactive = mode is OverlayMode.INTERACTIVE
        _set_click_through(self.window, not interactive)
        if not interactive:
            self._close_temporary()
            self._panel_menu.close_menu()
            self._bar.menu.close_menu()
        self._show_mode()
        if interactive:
            self.window.activateWindow()

        self._mode_handlers.call(mode)
        # Tools may show more in interactive mode, which a resized panel must
        # still fit.
        for panel in self._all_panels():
            if self.is_resized(panel):
                panel._fit_size()

    def _show_mode(self) -> None:
        """Show what the mode shows, and with a temporary panel only that."""
        alone = self._temporary is not None
        interactive = self._mode is OverlayMode.INTERACTIVE
        # The player looks at the game next to a temporary panel.
        self.window.dimmed = interactive and not alone
        self._bar.setVisible(interactive and not alone)
        self._update_options_visibility()
        self._update_cover_visibility()
        for panel in self._panels:
            self._update_panel_visibility(panel)

    def toggle_mode(self) -> None:
        """Switch between passive and interactive mode."""
        if self._mode is OverlayMode.PASSIVE:
            self.mode = OverlayMode.INTERACTIVE
        else:
            self.mode = OverlayMode.PASSIVE

    def _return_to_passive(self) -> None:
        self.mode = OverlayMode.PASSIVE

    def on_mode_changed(
        self, handler: Callable[[OverlayMode], None]
    ) -> Callable[[], None]:
        """Call ``handler`` with the new mode whenever it changes.

        Returns:
            A function that removes the handler again.
        """
        return self._mode_handlers.add(handler)

    @property
    def layers(self) -> Sequence[QWidget]:
        """The widgets that cover the whole overlay, see `add_layer`."""
        return list(self._layers)

    def add_layer(self, widget: QWidget) -> None:
        """Show ``widget`` over the whole overlay, below the panels.

        The mouse goes through it, to the game or the overlay below. It shows
        until the tool hides it, e.g. with ``widget.hide()``.
        """
        widget.setParent(self.window)
        widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        widget.setGeometry(self.window.rect())
        widget.lower()
        widget.show()
        self._layers.append(widget)

    def remove_layer(self, widget: QWidget) -> None:
        """Remove ``widget``, added with `add_layer`, and delete it."""
        self._layers.remove(widget)
        widget.deleteLater()

    @property
    def cover(self) -> QWidget | None:
        """The widget that covers the whole overlay in interactive mode, if any.

        The cover is above the panels and takes every click, so that the user
        deals with it before anything else, e.g. with a question that can't
        wait. It shows each time the overlay becomes interactive, until it is
        set to `None`. A cover set before is deleted.
        """
        return self._cover

    @cover.setter
    def cover(self, widget: QWidget | None) -> None:
        if self._cover is not None:
            self._cover.deleteLater()
        self._cover = widget
        if widget is not None:
            self._panel_menu.close_menu()
            widget.setParent(self.window)
            widget.setGeometry(self.window.rect())
            widget.raise_()
        self._update_cover_visibility()

    def _update_cover_visibility(self) -> None:
        if self._cover is not None:
            self._cover.setVisible(self._mode is OverlayMode.INTERACTIVE)

    def add_radial_menu(
        self, items: Sequence[RadialItem], on_chosen: Callable[[RadialItem], None]
    ) -> RadialMenu:
        """Create a closed radial menu with ``items``, see `RadialMenu`."""
        return RadialMenu(items, on_chosen, on_closed=self._report_menu_closed)

    def remove_radial_menu(self, menu: RadialMenu) -> None:
        """Remove ``menu``, added with `add_radial_menu`, and delete it."""
        menu._delete()

    def on_menu_closed(self, handler: Callable[[], None]) -> Callable[[], None]:
        """Call ``handler`` whenever a radial menu closes, chosen or not.

        Returns:
            A function that removes the handler again.
        """
        return self._menu_closed_handlers.add(handler)

    def _report_menu_closed(self) -> None:
        self._menu_closed_handlers.call()

    @property
    def panels(self) -> Sequence[OverlayPanel]:
        """The panels currently on the overlay, in the order they were added."""
        return list(self._panels)

    def add_panel(
        self,
        title: str,
        panel_id: str | None = None,
        *,
        on_demand: bool = False,
        temporary: bool = False,
    ) -> OverlayPanel:
        """Add an empty panel with ``title`` and return it.

        Args:
            title: Shown at the top of the panel.
            panel_id: Identifies the panel, e.g. to remember where the user
                moved it. Defaults to the title.
            on_demand: Show the panel only while it is opened with
                `open_panel` and the overlay is interactive, like the options.
                Such panels sit next to the options and can't be hidden in
                passive mode by the user.
            temporary: Show the panel alone, from when `open_panel` makes the
                overlay interactive until it is passive again, e.g. after a
                click next to the panel. It is as tall as the screen, next to
                the game's inventory or stash, and the user can only resize it,
                until poetk quits.

        Raises:
            ValueError: If the panel is to be both on demand and temporary.
        """
        if on_demand and temporary:
            raise ValueError("A panel can't be both on demand and temporary.")
        panel = OverlayPanel(
            title,
            panel_id,
            self._start_drag,
            self._finish_drag,
            on_demand=on_demand,
            temporary=temporary,
            on_minimize=(
                None if temporary else lambda panel: self.set_minimized(panel, True)
            ),
            on_changed=lambda panel: self._update_dock(),
        )
        self._panel_menu.watch(panel)
        self._watch_size(panel)
        panel.background_opacity = self._background_opacity()
        if temporary:
            panel.frame.setParent(self.window)
            panel.frame.hide()
            self._panels.append(panel)
            return panel
        if on_demand:
            # Like the options, don't grow into the free space next to them.
            panel.frame.setSizePolicy(
                QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Maximum
            )
            column = self._on_demand_column
        else:
            # Keep the space of a panel hidden in passive mode, so that the
            # others don't move when switching modes.
            size_policy = panel.frame.sizePolicy()
            size_policy.setRetainSizeWhenHidden(True)
            panel.frame.setSizePolicy(size_policy)
            column = self._panel_column
        column.insertWidget(column.count() - 1, panel.frame)
        self._panels.append(panel)
        self._place(panel)
        self._apply_size(panel)
        self._update_panel_visibility(panel)
        self._update_dock()
        return panel

    def remove_panel(self, panel: OverlayPanel) -> None:
        """Remove ``panel`` and its widgets from the overlay."""
        if panel is self._temporary:
            self.mode = OverlayMode.PASSIVE
        self._panels.remove(panel)
        self._open_panels.discard(panel)
        self._interactive_only.discard(panel)
        self._panel_menu.forget(panel)
        self._resize_watcher.forget(panel.frame)
        panel.frame.deleteLater()
        self._update_dock()

    @property
    def panel_positions(self) -> Mapping[str, Position]:
        """Where the user moved panels to, by panel id.

        Panels that aren't listed are placed automatically.
        """
        return {
            panel_id: (position.x(), position.y())
            for panel_id, position in self._positions.items()
        }

    def restore_panel_positions(self, positions: Mapping[str, Position]) -> None:
        """Move panels to where the user put them before, e.g. in an earlier session.

        This also applies to panels that are added later.
        """
        self._positions = {
            panel_id: QPoint(x, y) for panel_id, (x, y) in positions.items()
        }
        for panel in self._all_panels():
            self._place(panel)

    def reset_panel_positions(self) -> None:
        """Put all panels back where, and as large as, the overlay makes them.

        This also puts the icon bar back in the top right corner.
        """
        if not self._bar.at_default:
            self._bar.reset()
        self._sizes.clear()
        for panel in self._all_panels():
            panel._size = None
            self._return_to_layout(panel)
        self._report_positions()
        self._report_sizes()

    def reset_panel_position(self, panel: OverlayPanel) -> None:
        """Put ``panel`` back where, and as large as, the overlay makes it."""
        self._sizes.pop(panel.id, None)
        panel._size = None
        self._return_to_layout(panel)
        self._report_positions()
        self._report_sizes()

    @property
    def panel_sizes(self) -> Mapping[str, Size]:
        """The sizes the user gave panels, by panel id.

        Panels that aren't listed are as large as their content. Temporary
        panels aren't listed either: they keep their size only until poetk quits.
        """
        temporary = {panel.id for panel in self._panels if panel.temporary}
        return {
            panel_id: (size.width(), size.height())
            for panel_id, size in self._sizes.items()
            if panel_id not in temporary
        }

    def restore_panel_sizes(self, sizes: Mapping[str, Size]) -> None:
        """Resize panels like the user did before, e.g. in an earlier session.

        This also applies to panels that are added later.
        """
        self._sizes = {
            panel_id: QSize(width, height)
            for panel_id, (width, height) in sizes.items()
        }
        for panel in self._all_panels():
            self._apply_size(panel)

    def is_resized(self, panel: OverlayPanel) -> bool:
        """Whether the user gave ``panel`` a size of their own."""
        return panel.id in self._sizes

    def on_panels_resized(
        self, handler: Callable[[Mapping[str, Size]], None]
    ) -> Callable[[], None]:
        """Call ``handler`` with `panel_sizes` whenever they change.

        That is when the user finishes resizing a panel, and when the sizes
        are reset.

        Returns:
            A function that removes the handler again.
        """
        return self._size_handlers.add(handler)

    def is_moved(self, panel: OverlayPanel) -> bool:
        """Whether the user moved ``panel`` away from its automatic place."""
        return panel.id in self._positions

    @property
    def hidden_panels(self) -> Set[str]:
        """The ids of the panels that are hidden in passive mode."""
        return frozenset(self._hidden_when_passive)

    def can_hide(self, panel: OverlayPanel) -> bool:
        """Whether ``panel`` can be hidden in passive mode.

        Panels shown on demand, like the options, can't, nor can temporary
        panels: they don't show in passive mode anyway.
        """
        return not (panel.on_demand or panel.temporary)

    def open_panel(
        self,
        panel: OverlayPanel,
        at: Position | None = None,
        *,
        keep_minimized: bool = False,
    ) -> None:
        """Show ``panel``, which is on demand or temporary, see `add_panel`.

        A panel shown on demand stays open until `close_panel`, but is hidden
        while the overlay is passive. If the user minimized it, it shows again,
        unless ``keep_minimized`` is set.

        A temporary panel makes the overlay interactive, if the game has focus,
        and shows alone until the overlay is passive again. It opens next to
        the game's inventory if ``at`` is on the right half of the overlay, else
        next to its stash. ``at`` defaults to the mouse, e.g. on the item that
        the panel is about. Opening it again moves it.
        """
        if panel.temporary:
            self._open_temporary(panel, at)
            return
        self._open_panels.add(panel)
        if self.is_minimized(panel) and not keep_minimized:
            self.set_minimized(panel, False)
        else:
            self._update_panel_visibility(panel)
            self._update_dock()

    def close_panel(self, panel: OverlayPanel) -> None:
        """Hide ``panel``, which was opened with `open_panel`.

        Closing a temporary panel makes the overlay passive.
        """
        if panel.temporary:
            if panel is self._temporary:
                self.mode = OverlayMode.PASSIVE
            return
        self._open_panels.discard(panel)
        if self._panel_menu.panel is panel:
            self._panel_menu.close_menu()
        self._update_panel_visibility(panel)
        self._update_dock()

    def is_open(self, panel: OverlayPanel) -> bool:
        """Whether ``panel``, which is on demand or temporary, is open."""
        return panel in self._open_panels or panel is self._temporary

    def _open_temporary(self, panel: OverlayPanel, at: Position | None) -> None:
        if not self._game_focused:
            return  # The overlay is hidden.
        cursor = self.window.mapFromGlobal(QCursor.pos()) if at is None else QPoint(*at)
        self._next_to_inventory = cursor.x() > self.window.width() / 2
        if self._temporary is not None and self._temporary is not panel:
            self._close_temporary()
        self._temporary = panel
        self._panel_menu.close_menu()
        self._apply_size(panel)
        self._place(panel)
        panel.frame.raise_()
        if self._mode is OverlayMode.INTERACTIVE:
            self._show_mode()
        else:
            self.mode = OverlayMode.INTERACTIVE

    def _close_temporary(self) -> None:
        if self._temporary is None:
            return
        panel, self._temporary = self._temporary, None
        if self._panel_menu.panel is panel:
            self._panel_menu.close_menu()
        self._update_panel_visibility(panel)

    @property
    def panel_options(self) -> PanelOptions:
        """Finds the function that opens a panel's options, or `None`.

        The menu of a panel offers an options button if it finds one.
        """
        return self._panel_options

    @panel_options.setter
    def panel_options(self, options_for: PanelOptions) -> None:
        self._panel_options = options_for

    def options_for(self, panel: OverlayPanel) -> Callable[[], None] | None:
        """The function that opens the options of ``panel``, if it has options."""
        return self._panel_options(panel)

    def is_hidden_when_passive(self, panel: OverlayPanel) -> bool:
        """Whether ``panel`` is hidden in passive mode."""
        return panel.id in self._hidden_when_passive

    def set_hidden_when_passive(self, panel: OverlayPanel, hidden: bool) -> None:
        """Hide ``panel`` in passive mode, or show it again.

        In interactive mode, hidden panels are shown faded, so the user can
        show them again.
        """
        if hidden:
            self._hidden_when_passive.add(panel.id)
        else:
            self._hidden_when_passive.discard(panel.id)
        self._update_panel_visibility(panel)
        self._visibility_handlers.call(self.hidden_panels)

    def is_interactive_only(self, panel: OverlayPanel) -> bool:
        """Whether its tool shows ``panel`` only in interactive mode."""
        return panel in self._interactive_only

    def set_interactive_only(self, panel: OverlayPanel, interactive_only: bool) -> None:
        """Show ``panel`` only in interactive mode, or in both modes again.

        Unlike `set_hidden_when_passive`, this is the tool's choice, e.g. while
        the panel has nothing to show in passive mode. So the overlay doesn't
        remember it, and doesn't fade the panel in interactive mode.
        """
        if interactive_only:
            self._interactive_only.add(panel)
        else:
            self._interactive_only.discard(panel)
        self._update_panel_visibility(panel)

    def restore_hidden_panels(self, panel_ids: Iterable[str]) -> None:
        """Hide panels in passive mode, e.g. like in an earlier session.

        This also applies to panels that are added later.
        """
        self._hidden_when_passive = set(panel_ids)
        for panel in self._panels:
            self._update_panel_visibility(panel)

    def on_panels_hidden(
        self, handler: Callable[[Set[str]], None]
    ) -> Callable[[], None]:
        """Call ``handler`` with `hidden_panels` whenever the user hides or shows one.

        Returns:
            A function that removes the handler again.
        """
        return self._visibility_handlers.add(handler)

    @property
    def minimized_panels(self) -> Set[str]:
        """The ids of the panels the user minimized."""
        return frozenset(self._minimized)

    def is_minimized(self, panel: OverlayPanel) -> bool:
        """Whether the user minimized ``panel``."""
        return panel.id in self._minimized

    def set_minimized(self, panel: OverlayPanel, minimized: bool) -> None:
        """Minimize ``panel``, or show it again.

        A minimized panel is hidden in both modes. In interactive mode, a
        button in the icon bar shows it again.
        """
        if minimized:
            self._minimized.add(panel.id)
            if self._panel_menu.panel is panel:
                self._panel_menu.close_menu()
        else:
            self._minimized.discard(panel.id)
        self._update_panel_visibility(panel)
        self._update_dock()
        self._minimize_handlers.call(self.minimized_panels)

    def restore_minimized_panels(self, panel_ids: Iterable[str]) -> None:
        """Minimize panels, e.g. like in an earlier session.

        This also applies to panels that are added later.
        """
        self._minimized = set(panel_ids)
        for panel in self._panels:
            self._update_panel_visibility(panel)
        self._update_dock()

    def on_panels_minimized(
        self, handler: Callable[[Set[str]], None]
    ) -> Callable[[], None]:
        """Call ``handler`` with `minimized_panels` whenever they change.

        Returns:
            A function that removes the handler again.
        """
        return self._minimize_handlers.add(handler)

    @property
    def dock_buttons(self) -> Sequence[QPushButton]:
        """The buttons that show minimized panels again, from the options icon on."""
        return self._bar.dock_buttons

    def _update_dock(self) -> None:
        """Offer a button for each minimized panel that would show otherwise."""
        self._bar.dock_buttons = [
            self._dock_button(panel)
            for panel in self._panels
            if self.is_minimized(panel) and (not panel.on_demand or self.is_open(panel))
        ]

    @property
    def icon_bar_position(self) -> Position | None:
        """Where the user moved the icon bar to, or `None` for the top right corner.

        It is the top left corner of the options icon, which stays in place
        while the bar turns, and while buttons of minimized panels come and go.
        """
        position = self._bar.position
        return None if position is None else (position.x(), position.y())

    @icon_bar_position.setter
    def icon_bar_position(self, position: Position | None) -> None:
        self._bar.position = None if position is None else QPoint(*position)
        self._place(self._options_panel)

    @property
    def icon_bar_direction(self) -> IconBarDirection:
        """Which way the icon bar grows from the options icon."""
        return self._bar.direction

    @icon_bar_direction.setter
    def icon_bar_direction(self, direction: IconBarDirection) -> None:
        self._bar.direction = direction
        self._place(self._options_panel)

    def on_icon_bar_moved(self, handler: Callable[[], None]) -> Callable[[], None]:
        """Call ``handler`` whenever the user moves, turns or resets the icon bar.

        Returns:
            A function that removes the handler again.
        """
        return self._icon_bar_handlers.add(handler)

    def _icon_bar_moving(self) -> None:
        self._panel_menu.close_menu()
        self._place(self._options_panel)  # It opens next to the options icon.

    def _report_icon_bar_moved(self) -> None:
        self._icon_bar_handlers.call()

    def _dock_button(self, panel: OverlayPanel) -> QPushButton:
        if panel.icon is None:
            button = QPushButton(panel.initials)
        else:
            button = QPushButton(theme.icon(panel.icon), "")
            button.setIconSize(ICON_SIZE)
        button.setFixedSize(_PANEL_MENU_BUTTON_SIZE, _PANEL_MENU_BUTTON_SIZE)
        button.setToolTip(f"Show {panel.title}")
        theme.style(button, _dock_button_style)
        button.clicked.connect(lambda: self.set_minimized(panel, False))
        return button

    def _update_panel_visibility(self, panel: OverlayPanel) -> None:
        interactive = self._mode is OverlayMode.INTERACTIVE
        panel.interactive = interactive
        if self._temporary is not None or panel.temporary:
            panel.frame.setVisible(panel is self._temporary and interactive)
            return
        minimized = self.is_minimized(panel)
        if panel.on_demand:
            panel.frame.setVisible(
                self.is_open(panel) and interactive and not minimized
            )
            return
        hidden = self.is_hidden_when_passive(panel)
        passive = not (hidden or self.is_interactive_only(panel))
        panel.frame.setVisible((interactive or passive) and not minimized)
        panel.faded = interactive and hidden

    def on_panels_moved(
        self, handler: Callable[[Mapping[str, Position]], None]
    ) -> Callable[[], None]:
        """Call ``handler`` with `panel_positions` whenever they change.

        That is when the user drops a panel, and when the positions are reset.

        Returns:
            A function that removes the handler again.
        """
        return self._position_handlers.add(handler)

    def _all_panels(self) -> list[OverlayPanel]:
        return [*self._panels, self._options_panel]

    def _place(self, panel: OverlayPanel) -> None:
        """Move ``panel`` to its remembered position, if it has one."""
        if panel.temporary:
            self._place_temporary(panel)
            return
        position = self._positions.get(panel.id)
        if position is None:
            if panel is self._options_panel:
                self._place_options_next_to_icon()
            return
        self._release_from_layout(panel)
        if self._shown:
            position = _keep_inside(position, panel.frame, self.window)
        panel.frame.move(position)

    def _place_options_next_to_icon(self) -> None:
        """Open the options next to the options icon, on the side with room."""
        options = self._options_panel.frame
        if self._bar.at_default:
            # Below the icon, beside the panels opened on demand.
            self._content.removeWidget(options)
            self._content.addWidget(options, alignment=Qt.AlignmentFlag.AlignTop)
            return
        self._release_from_layout(self._options_panel)
        icon = self._bar.options_icon_geometry()
        screen = self.window.rect()
        on_the_right = icon.center().x() > screen.center().x()
        at_the_top = icon.center().y() < screen.center().y()
        if self._bar.direction.is_horizontal:
            x = icon.right() + 1 - options.width() if on_the_right else icon.left()
            if at_the_top:
                y = icon.bottom() + 1 + _PANEL_MENU_GAP
            else:
                y = icon.top() - _PANEL_MENU_GAP - options.height()
        else:
            if on_the_right:
                x = icon.left() - _PANEL_MENU_GAP - options.width()
            else:
                x = icon.right() + 1 + _PANEL_MENU_GAP
            y = icon.top() if at_the_top else icon.bottom() + 1 - options.height()
        options.move(_keep_inside(QPoint(x, y), options, self.window))

    def _place_temporary(self, panel: OverlayPanel) -> None:
        """Put ``panel`` next to the game's inventory or stash, at the top."""
        game_panel = round(self.window.height() * _GAME_PANEL_WIDTH)
        if self._next_to_inventory:
            x = self.window.width() - game_panel - panel.frame.width()
        else:
            x = game_panel
        position = QPoint(x, 0)
        panel.frame.move(_keep_inside(position, panel.frame, self.window))

    def _release_from_layout(self, panel: OverlayPanel) -> None:
        """Let a moved panel stay where the user puts it."""
        self._panel_column.removeWidget(panel.frame)
        self._on_demand_column.removeWidget(panel.frame)
        self._content.removeWidget(panel.frame)
        panel._fit_size()

    def _start_drag(self, panel: OverlayPanel) -> None:
        self._panel_menu.close_menu()
        self._release_from_layout(panel)

    def _return_to_layout(self, panel: OverlayPanel) -> None:
        self._positions.pop(panel.id, None)
        if panel.temporary:
            self._apply_size(panel)
            self._place(panel)
            return
        if panel is self._options_panel:
            self._place_options_next_to_icon()
        else:
            # Keep the order in which the panels were added.
            column = self._on_demand_column if panel.on_demand else self._panel_column
            column.removeWidget(panel.frame)
            earlier = self._panels[: self._panels.index(panel)]
            index = sum(
                1
                for other in earlier
                if other.on_demand == panel.on_demand and not self.is_moved(other)
            )
            column.insertWidget(index, panel.frame)
        panel._fit_size()

    def _finish_drag(self, panel: OverlayPanel, mouse_over_panel: bool) -> None:
        self._bar.raise_()  # The panel was raised to move above the others.
        self._positions[panel.id] = panel.frame.pos()
        self._report_positions()
        if mouse_over_panel:
            self._panel_menu.reopen(panel)

    def _report_positions(self) -> None:
        self._position_handlers.call(self.panel_positions)

    def _apply_size(self, panel: OverlayPanel) -> None:
        """Give ``panel`` the size the user chose for it, if they did.

        On a screen too small for that size, the panel fills the screen.
        """
        size = self._sizes.get(panel.id)
        if size is None and panel.temporary:
            size = QSize(_TEMPORARY_PANEL_WIDTH, self.window.height())
        if size is not None and self._shown:
            size = size.boundedTo(self.window.size())
        panel._size = size
        panel._fit_size()

    def _watch_size(self, panel: OverlayPanel) -> None:
        """Keep ``panel`` on the screen also when its content grows."""
        self._resize_watcher.watch(panel.frame, lambda: self._keep_on_screen(panel))

    def _keep_on_screen(self, panel: OverlayPanel) -> None:
        position = self._positions.get(panel.id)
        if position is not None and self._shown:
            # From where the user put it, so it returns there as it shrinks.
            panel.frame.move(_keep_inside(position, panel.frame, self.window))

    def _start_resize(self, panel: OverlayPanel) -> None:
        self._resize_start = panel.frame.size()

    def _resize(self, panel: OverlayPanel, moved: QPoint) -> None:
        """Resize ``panel`` by ``moved``, keeping it on the overlay."""
        assert self._resize_start is not None, "Resizing starts with a press."
        corner = panel.frame.geometry().topLeft()
        largest = QSize(
            self.window.width() - corner.x(), self.window.height() - corner.y()
        )
        size = (
            QSize(
                self._resize_start.width() + moved.x(),
                self._resize_start.height() + moved.y(),
            )
            .boundedTo(largest)
            .expandedTo(panel.minimum_size)
        )
        self._sizes[panel.id] = size
        self._apply_size(panel)

    def _finish_resize(self, panel: OverlayPanel) -> None:
        self._resize_start = None
        self._report_sizes()

    def _report_sizes(self) -> None:
        self._size_handlers.call(self.panel_sizes)
