"""What the Whispers panel shows: tabs, a conversation, and the history."""

from collections.abc import Sequence
from functools import partial
from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QTabBar,
    QVBoxLayout,
    QWidget,
)

from poetk import icon_button, theme
from poetk_whispers.conversations import Conversations
from poetk_whispers.transcript import Transcript, format_day

ICONS = Path(__file__).with_name("icons")

HISTORY_STYLE = "QListWidget { border: none; } QListWidget::item { padding: 2px 6px; }"
"""Compact rows, and no line at the right, as nothing is next to the list."""

CLOSE_BUTTON_SIZE = 16
CLOSE_ICON_SIZE = QSize(10, 10)


class PlayerTabs(QTabBar):
    """A tab with a close button for each open conversation."""

    chosen = Signal(str)
    """The user clicked the tab of this player."""

    closed = Signal(str)
    """The user clicked the close button on the tab of this player."""

    def __init__(self) -> None:
        """Create the bar, without tabs."""
        super().__init__()
        self.setDrawBase(False)
        self.setExpanding(False)
        # Many tabs scroll instead of making the panel wider.
        self.setUsesScrollButtons(True)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.currentChanged.connect(self._choose)  # Also with the mouse wheel.
        self.tabBarClicked.connect(self._choose)  # Also the tab that is selected.

    @property
    def players(self) -> Sequence[str]:
        """Whose tabs there are, from left to right."""
        return [self.tabText(index) for index in range(self.count())]

    def show_players(self, players: Sequence[str], shown: str | None) -> None:
        """Have tabs for ``players``, with that of ``shown`` selected."""
        self.blockSignals(True)
        if players != self.players:
            while self.count():
                self.removeTab(0)
            for player in players:
                index = self.addTab(player)
                self.setTabButton(
                    index, QTabBar.ButtonPosition.RightSide, self._close_button(player)
                )
        if shown is not None:
            self.setCurrentIndex(players.index(shown))
        self.blockSignals(False)

    def _choose(self, index: int) -> None:
        if index >= 0:  # Else the click was next to the tabs.
            self.chosen.emit(self.tabText(index))

    def _close_button(self, player: str) -> QPushButton:
        button = QPushButton(theme.icon(ICONS / "close.svg"), "")
        button.setIconSize(CLOSE_ICON_SIZE)
        button.setFixedSize(CLOSE_BUTTON_SIZE, CLOSE_BUTTON_SIZE)
        button.setToolTip("Close")
        theme.style(button, _close_button_style)
        button.clicked.connect(partial(self.closed.emit, player))
        return button


class History(QWidget):
    """Finds every conversation, also those without a tab."""

    chosen = Signal(str)
    """The user clicked the conversation with this player."""

    def __init__(self) -> None:
        """Create the history, without conversations."""
        super().__init__()
        self._conversations = Conversations([])
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search players and messages")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(lambda: self._list())
        self.players = QListWidget()
        self.players.setStyleSheet(HISTORY_STYLE)
        self.players.itemClicked.connect(
            lambda item: self.chosen.emit(item.data(Qt.ItemDataRole.UserRole))
        )
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.search)
        layout.addWidget(self.players)

    def show_conversations(self, conversations: Conversations) -> None:
        """List ``conversations``, or those of them that match the search."""
        self._conversations = conversations
        self._list()

    def _list(self) -> None:
        self.players.clear()
        for player in self._conversations.search(self.search.text()):
            newest = self._conversations.whispers_with(player)[-1]
            item = QListWidgetItem(f"{player}, {format_day(newest.timestamp)}")
            item.setData(Qt.ItemDataRole.UserRole, player)
            self.players.addItem(item)


class WhispersView(QWidget):
    """The open conversations in tabs, with a button that shows the history."""

    def __init__(self) -> None:
        """Create the view. The tool connects its signals."""
        super().__init__()
        self.tabs = PlayerTabs()
        self.history_button = icon_button(ICONS / "history.svg", "All conversations")
        self.history_button.setCheckable(True)
        self.history_button.toggled.connect(lambda: self._show_page())
        self.transcript = Transcript()
        self.reply = icon_button(ICONS / "reply.svg", "Reply in the game's chat")
        self.invite = icon_button(ICONS / "invite.svg", "Invite to your party")
        self.hideout = icon_button(ICONS / "hideout.svg", "Visit their hideout")
        self.copy = icon_button(ICONS / "copy.svg", "Copy the name")
        self.history = History()

        top = QHBoxLayout()
        top.addWidget(self.tabs, stretch=1)
        top.addWidget(self.history_button)
        buttons = QHBoxLayout()
        for button in (self.reply, self.invite, self.hideout, self.copy):
            buttons.addWidget(button)
        buttons.addStretch()
        conversation = QWidget()
        page = QVBoxLayout(conversation)
        page.setContentsMargins(0, 0, 0, 0)
        page.addWidget(self.transcript)
        page.addLayout(buttons)
        self.pages = QStackedWidget()
        self.pages.addWidget(conversation)
        self.pages.addWidget(self.history)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(top)
        layout.addWidget(self.pages)
        self._show_page()

    @property
    def shows_history(self) -> bool:
        """Whether the history shows, instead of a conversation."""
        return self.pages.currentWidget() is self.history

    def show_tabs(self, players: Sequence[str], shown: str | None) -> None:
        """Have tabs for ``players``, with that of ``shown`` selected.

        Without tabs, the history shows.
        """
        self.tabs.show_players(players, shown)
        self._show_page()

    def _show_page(self) -> None:
        has_tabs = self.tabs.count() > 0
        self.history_button.setEnabled(has_tabs)
        shows_history = self.history_button.isChecked() or not has_tabs
        self.pages.setCurrentIndex(1 if shows_history else 0)


def _close_button_style(colors: theme.Theme) -> str:
    hovered = theme.translucent(colors.accent, 60)
    return f"""
QPushButton {{ background: transparent; border: none; padding: 0; }}
QPushButton:hover {{ background: {hovered}; }}
"""
