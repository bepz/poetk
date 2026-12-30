"""The Whispers tool: conversations with other players on the overlay."""

from datetime import datetime

from pydantic import BaseModel, Field
from PySide6.QtGui import QGuiApplication

from poetk import ChatMessage, OverlayMode, Tool
from poetk_whispers.conversations import WHISPER_MARK, Conversations, is_whisper
from poetk_whispers.view import ICONS, WhispersView


class WhispersState(BaseModel):
    """What the tool remembers between sessions. The whispers are in the game's log."""

    open_tabs: list[str] = Field(
        default_factory=list, description="The players whose conversation is open."
    )
    read_until: datetime | None = Field(
        default=None,
        description="When the newest whisper that the tool knows was sent. Newer "
        "ones, sent while poetk was closed, open their tab on the next start.",
    )


class Whispers(Tool):
    """Shows what the user and other players whispered, in a tab for each player."""

    name = "Whispers"
    icon = ICONS / "whispers.svg"

    def start(self) -> None:
        """Read the whispers so far, and open the tabs that were open last time."""
        self._state_file = self.context.state_file(WhispersState)
        self._state = self._state_file.load()
        messages = self.context.read_past_events(ChatMessage, containing=WHISPER_MARK)
        whispers = [message for message in messages if is_whisper(message)]
        self.conversations = Conversations(whispers)
        self._open = self._tabs_to_open(whispers)
        self.shown = next(iter(self.open_tabs), None)
        """The player whose conversation shows."""

        self.view = WhispersView()
        # Panels on demand show in interactive mode only.
        panel = self.context.add_panel("conversations", self.name, on_demand=True)
        panel.icon = self.icon
        panel.add_widget(self.view)
        panel.open(keep_minimized=True)

        view = self.view
        view.tabs.chosen.connect(self._choose)
        view.tabs.closed.connect(self._close)
        view.history.chosen.connect(self._open_from_history)
        view.reply.clicked.connect(lambda: self._reply())
        view.invite.clicked.connect(lambda: self._send_command("invite"))
        view.hideout.clicked.connect(lambda: self._send_command("hideout"))
        view.copy.clicked.connect(lambda: self._copy_name())
        self.context.subscribe(ChatMessage, self._receive)
        self._save()
        self._show()

    @property
    def open_tabs(self) -> list[str]:
        """The players with a tab, the one with the newest whisper first."""
        return [player for player in self.conversations.players if player in self._open]

    def _tabs_to_open(self, whispers: list[ChatMessage]) -> set[str]:
        """The tabs of last time, and those for ``whispers`` that came since then."""
        tabs = set(self._state.open_tabs)
        if not whispers:
            return tabs
        # On the first start, only whispers from now on open tabs.
        read_until = self._state.read_until or whispers[-1].timestamp
        tabs.update(
            whisper.sender for whisper in whispers if whisper.timestamp > read_until
        )
        self._read(whispers[-1])
        return tabs

    def _read(self, whisper: ChatMessage) -> None:
        # The clock goes back when summer time ends.
        read_until = self._state.read_until or whisper.timestamp
        self._state.read_until = max(read_until, whisper.timestamp)

    def _receive(self, message: ChatMessage) -> None:
        if not is_whisper(message):
            return
        self.conversations.add(message)
        self._read(message)
        self._open.add(message.sender)
        # Don't take away the conversation that the user reads.
        interactive = self.context.mode is OverlayMode.INTERACTIVE
        reading = interactive and self.shown is not None
        if not reading:
            self.shown = message.sender
        self._save()
        self._show(keep_place=reading)

    def _choose(self, player: str, whisper: ChatMessage | None = None) -> None:
        self.shown = player
        self.view.history_button.setChecked(False)
        self._show(marked=whisper)

    def _close(self, player: str) -> None:
        tabs = self.open_tabs
        index = tabs.index(player)
        tabs.remove(player)
        self._open.remove(player)
        if player == self.shown:
            # The next tab, or the one before if it was the last.
            self.shown = tabs[min(index, len(tabs) - 1)] if tabs else None
        self._save()
        self._show()

    def _open_from_history(self, player: str, whisper: ChatMessage | None) -> None:
        self._open.add(player)
        self._save()
        self._choose(player, whisper)

    def _reply(self) -> None:
        self.context.write_to_chat(f"@{self.shown} ", send=False)

    def _send_command(self, command: str) -> None:
        self.context.write_to_chat(f"/{command} {self.shown}")

    def _copy_name(self) -> None:
        assert self.shown is not None  # The button shows with a conversation only.
        QGuiApplication.clipboard().setText(self.shown)

    def _save(self) -> None:
        self._state.open_tabs = self.open_tabs
        self._state_file.save(self._state)

    def _show(
        self, *, keep_place: bool = False, marked: ChatMessage | None = None
    ) -> None:
        self.view.show_tabs(self.open_tabs, self.shown)
        self.view.history.show_conversations(self.conversations)
        if self.shown is not None:
            whispers = self.conversations.whispers_with(self.shown)
            self.view.transcript.show_whispers(
                whispers, keep_place=keep_place, marked=marked
            )
