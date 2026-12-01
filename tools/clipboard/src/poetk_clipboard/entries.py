"""The texts the clipboard keeps."""

from pydantic import BaseModel, Field

LABEL_LENGTH = 24
"""How much of a text an entry without a label shows in the ring."""


class Entry(BaseModel):
    """A text to write into the game."""

    text: str = ""
    label: str = Field(default="", description="Shown in the ring instead of the text.")
    send: bool = Field(
        default=False,
        description="Press Enter before and after the text, e.g. to send it to chat.",
    )

    @property
    def title(self) -> str:
        """The label, or else the start of the text's first line."""
        if self.label.strip():
            return self.label.strip()
        first_line = self.text.strip().split("\n")[0]
        if len(first_line) > LABEL_LENGTH:
            return first_line[: LABEL_LENGTH - 1] + "…"  # An ellipsis.
        return first_line


class Entries(BaseModel):
    """What the clipboard keeps between sessions."""

    entries: list[Entry] = Field(default_factory=list)
