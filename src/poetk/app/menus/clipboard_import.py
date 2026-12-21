"""Turns what the Clipboard, a tool until poetk 0.13, kept into a menu.

The Clipboard had one menu, with its entries in its state file and its hotkey
in its options. Both stay as they are, for the user to go back to that poetk.
"""

from pathlib import Path

from pydantic import BaseModel, Field

from poetk.app.menus.config import (
    ChatCommand,
    Menu,
    MenuAction,
    MenuItem,
    PasteText,
    UseHotkey,
)
from poetk.hotkeys import Hotkey
from poetk.state import StateFile

MENU_NAME = "Clipboard"


class _Hotkey(BaseModel):
    action: str
    title: str


class _Entry(BaseModel):
    text: str = ""
    label: str = ""
    send: bool = False
    hotkey: _Hotkey | None = None

    @property
    def action(self) -> MenuAction:
        if self.hotkey is not None:
            return UseHotkey(id=self.hotkey.action, title=self.hotkey.title)
        if self.send:
            return ChatCommand(text=self.text)
        return PasteText(text=self.text)


class _State(BaseModel):
    entries: list[_Entry] = Field(default_factory=list)


class _Clipboard(BaseModel):
    menu_hotkey: Hotkey | None = None


class _Tools(BaseModel):
    clipboard: _Clipboard = Field(default_factory=_Clipboard)


class _Poetk(BaseModel):
    enabled_tools: dict[str, bool] = Field(default_factory=dict)


class _Options(BaseModel):
    poetk: _Poetk = Field(default_factory=_Poetk)
    tools: _Tools = Field(default_factory=_Tools)


def import_clipboard(options_file: Path, tools_dir: Path) -> Menu | None:
    """The menu of the Clipboard, or `None` if the user never filled it.

    Its hotkey is left out if the user had switched the Clipboard off.

    Args:
        options_file: The options of poetk and its tools.
        tools_dir: The folder with the tools' data folders.
    """
    entries = StateFile(tools_dir / "clipboard" / "state.json", _State).load().entries
    if not entries:
        return None
    options = StateFile(options_file, _Options).load()
    enabled = options.poetk.enabled_tools.get("clipboard", True)
    return Menu(
        name=MENU_NAME,
        hotkey=options.tools.clipboard.menu_hotkey if enabled else None,
        items=[MenuItem(label=entry.label, action=entry.action) for entry in entries],
    )
