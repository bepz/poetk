"""The panels tools show their widgets on."""

from collections.abc import Callable, Sequence
from pathlib import Path

from PySide6.QtWidgets import QLabel, QWidget

from poetk.overlay import Overlay, OverlayPanel, Position


class Panel:
    """A region of the overlay where a tool shows its widgets.

    Get one from `ToolContext.panel` or `ToolContext.add_panel`. The user
    can move, resize, hide and minimize it; the widgets on it share its space
    like in any Qt layout.
    """

    def __init__(
        self, panel: OverlayPanel, overlay: Overlay, key: str | None = None
    ) -> None:
        """Wrap ``panel`` of ``overlay``. poetk does this for the tool."""
        self._panel = panel
        self._overlay = overlay
        self._key = key

    @property
    def key(self) -> str | None:
        """The key the panel was added with, or `None` for `ToolContext.panel`.

        See `ToolContext.add_panel`.
        """
        return self._key

    @property
    def title(self) -> str:
        """Shown at the top of the panel; change it e.g. to name what it shows."""
        return self._panel.title

    @title.setter
    def title(self, title: str) -> None:
        self._panel.title = title

    @property
    def icon(self) -> Path | None:
        """An image file, shown on the button of the minimized panel.

        While the user minimizes the panel, a button in the icon bar, next to
        the options icon, shows it again. Without an icon, the button shows
        the first letters of the title's first two words, such as RE for
        *Route editor*. An SVG icon shows in the theme's accent, see
        `poetk.theme.icon`.
        """
        return self._panel.icon

    @icon.setter
    def icon(self, icon: Path | None) -> None:
        self._panel.icon = icon

    @property
    def close_handler(self) -> Callable[[], None] | None:
        """Called by a close button in the panel's title, which shows if set.

        For panels the user can close, like an editor opened on demand or a
        panel the user added. The handler does the closing, e.g. with `close`
        or `ToolContext.remove_panel`. `None` removes the button again.
        """
        return self._panel.close_handler

    @close_handler.setter
    def close_handler(self, handler: Callable[[], None] | None) -> None:
        self._panel.close_handler = handler

    @property
    def widgets(self) -> Sequence[QWidget]:
        """The widgets on the panel, in the order they were added."""
        return self._panel.widgets

    def add_widget(self, widget: QWidget) -> None:
        """Add any Qt widget below the others."""
        self._panel.add_widget(widget)

    def add_label(self, text: str = "") -> QLabel:
        """Add a text label and return it for later updates."""
        return self._panel.add_label(text)

    def clear(self) -> None:
        """Remove all widgets from the panel."""
        self._panel.clear()

    def set_interactive_only(self, widget: QWidget) -> None:
        """Show ``widget`` only while the overlay is interactive.

        Use it for controls the player needs only to change something, like
        buttons. ``widget`` must be on the panel, or inside a widget on it.
        A panel the user resized gives back the space of such widgets in
        passive mode: their width if they sit beside the others, else their
        height.
        """
        self._panel.set_interactive_only(widget)

    @property
    def is_open(self) -> bool:
        """Whether a panel that is on demand or temporary is open."""
        return self._overlay.is_open(self._panel)

    def open(self, at: Position | None = None, *, keep_minimized: bool = False) -> None:
        """Show a panel that was added with ``on_demand=True`` or ``temporary=True``.

        A panel shown on demand stays open until `close`, but is hidden while
        the overlay is passive. If the user minimized it, it shows again. Set
        ``keep_minimized`` to leave it minimized, e.g. when the tool opens the
        panel on its start rather than because the user asked for it.

        A temporary panel makes the overlay interactive and shows alone, until
        the user clicks next to it or the overlay becomes passive otherwise. It
        opens next to the game's inventory if ``at`` is on the right half of the
        overlay, else next to its stash. ``at`` is the mouse unless given, e.g.
        on the item the panel is about.
        """
        self._overlay.open_panel(self._panel, at, keep_minimized=keep_minimized)

    def close(self) -> None:
        """Hide a panel that was opened with `open`.

        Closing a temporary panel makes the overlay passive.
        """
        self._overlay.close_panel(self._panel)

    @property
    def hidden_when_passive(self) -> bool:
        """Whether the panel is hidden while the overlay is passive.

        This is the setting the user changes with the eye button in the
        panel's menu, and poetk remembers it the same way. In interactive
        mode, hidden panels are shown faded.
        """
        return self._overlay.is_hidden_when_passive(self._panel)

    @hidden_when_passive.setter
    def hidden_when_passive(self, hidden: bool) -> None:
        self._overlay.set_hidden_when_passive(self._panel, hidden)

    @property
    def interactive_only(self) -> bool:
        """Whether the panel shows only while the overlay is interactive.

        Set it while the panel has nothing to show the player, e.g. a list
        that is empty. Unlike `hidden_when_passive`, it is the tool's choice
        and not the user's: poetk doesn't remember it, and the panel isn't
        faded in interactive mode.
        """
        return self._overlay.is_interactive_only(self._panel)

    @interactive_only.setter
    def interactive_only(self, interactive_only: bool) -> None:
        self._overlay.set_interactive_only(self._panel, interactive_only)
