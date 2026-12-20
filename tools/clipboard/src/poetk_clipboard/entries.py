"""What the clipboard keeps: texts, and hotkeys of other tools."""

from pydantic import BaseModel, Field

LABEL_LENGTH = 24
"""How much of a text an entry without a label shows in the ring."""


class ToolHotkey(BaseModel):
    """A hotkey of a tool, which an entry uses without pressing its key."""

    action: str = Field(description="The id of the action that poetk knows it by.")
    title: str = Field(description="Shown also while the tool is off.")


class Entry(BaseModel):
    """A text to write into the game, or a hotkey of a tool to use."""

    text: str = ""
    label: str = Field(default="", description="Shown in the ring instead of the text.")
    send: bool = Field(
        default=False,
        description="Press Enter before and after the text, e.g. to send it to chat.",
    )
    hotkey: ToolHotkey | None = Field(
        default=None, description="Used instead of writing the text."
    )

    @property
    def title(self) -> str:
        """The label, or else the hotkey's title or the start of the text."""
        if self.label.strip():
            return self.label.strip()
        if self.hotkey is not None:
            return self.hotkey.title
        first_line = self.text.strip().split("\n")[0]
        if len(first_line) > LABEL_LENGTH:
            return first_line[: LABEL_LENGTH - 1] + "…"  # An ellipsis.
        return first_line


class Entries(BaseModel):
    """What the clipboard keeps between sessions."""

    entries: list[Entry] = Field(default_factory=list)
