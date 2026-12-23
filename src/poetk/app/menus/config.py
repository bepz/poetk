"""The user's menus, stored in the ``menus`` section of the options file."""

import logging
from collections.abc import Mapping
from enum import StrEnum
from typing import Annotated, Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator

from poetk.hotkeys import Hotkey

logger = logging.getLogger(__name__)

MENUS_SECTION = "menus"

TITLE_LENGTH = 24
"""How much of a text an item without a label shows in the menu."""

UNNAMED_MENU = "Unnamed menu"
DELETED_MENU = "Deleted menu"
"""Shown for an item that opens a menu that is gone."""


class Chat(StrEnum):
    """Where a message in the game's chat goes."""

    LOCAL = "local"
    GLOBAL = "global"
    TRADE = "trade"
    PARTY = "party"
    GUILD = "guild"
    WHISPER = "whisper"


CHAT_PREFIXES: Mapping[Chat, str] = {
    Chat.LOCAL: "",
    Chat.GLOBAL: "#",
    Chat.TRADE: "$",
    Chat.PARTY: "%",
    Chat.GUILD: "&",
    Chat.WHISPER: "@",
}
"""What a message starts with for the game to send it to a chat."""

COMMAND_PREFIX = "/"


class ChatCommand(BaseModel):
    """Sends a command or a message in the game's chat."""

    kind: Literal["chat"] = "chat"
    chat: Chat = Chat.LOCAL
    recipient: str = Field(default="", description="Who gets a whisper.")
    text: str = ""

    @property
    def message(self) -> str:
        """What to write into the chat. Empty while something is missing.

        A command like ``/hideout`` does the same in every chat, but only
        without a prefix.
        """
        text = self.text.strip()
        if not text or text.startswith(COMMAND_PREFIX):
            return text
        prefix = CHAT_PREFIXES[self.chat]
        if self.chat is not Chat.WHISPER:
            return prefix + text
        recipient = self.recipient.strip().removeprefix(prefix)
        return f"{prefix}{recipient} {text}" if recipient else ""

    @property
    def is_complete(self) -> bool:
        """Whether there is something to send."""
        return bool(self.message)


class PasteText(BaseModel):
    """Pastes a text into the field that has the focus."""

    kind: Literal["paste"] = "paste"
    text: str = ""

    @property
    def is_complete(self) -> bool:
        """Whether there is something to paste."""
        return bool(self.text)


class UseHotkey(BaseModel):
    """Does what a hotkey of a tool does, without pressing its key."""

    kind: Literal["hotkey"] = "hotkey"
    id: str = Field(description="The id of the action that poetk knows it by.")
    title: str = Field(description="Shown also while the tool is off.")

    @property
    def is_complete(self) -> bool:
        """Always, as there is no way to choose no hotkey."""
        return True


class OpenMenu(BaseModel):
    """Shows another menu instead."""

    kind: Literal["menu"] = "menu"
    menu: str | None = Field(default=None, description="The id of the other menu.")

    @property
    def is_complete(self) -> bool:
        """Whether the user chose a menu."""
        return self.menu is not None


type MenuAction = ChatCommand | PasteText | UseHotkey | OpenMenu


class MenuItem(BaseModel):
    """An item of a menu, and what it does."""

    label: str = Field(default="", description="Shown instead of what it does.")
    action: Annotated[MenuAction, Field(discriminator="kind")] = Field(
        default_factory=ChatCommand
    )

    def title(self, menu_titles: Mapping[str, str]) -> str:
        """The label, or else what the action does, like the start of its text.

        Args:
            menu_titles: The titles of the menus, by id.
        """
        if self.label.strip():
            return self.label.strip()
        action = self.action
        if isinstance(action, UseHotkey):
            return action.title
        if isinstance(action, OpenMenu):
            menu = action.menu
            return "" if menu is None else menu_titles.get(menu, DELETED_MENU)
        return _shorten(action.text)


def _shorten(text: str) -> str:
    first_line = text.strip().split("\n")[0]
    if len(first_line) > TITLE_LENGTH:
        return first_line[: TITLE_LENGTH - 1] + "…"
    return first_line


class MenuType(StrEnum):
    """How a menu looks and works."""

    RADIAL = "radial"
    """A ring around the mouse, see `poetk.radial_menu`."""


class Menu(BaseModel):
    """A menu that the user made."""

    id: str = Field(default_factory=lambda: uuid4().hex)
    """Stays the same when the user renames the menu, for items that open it."""

    type: MenuType = MenuType.RADIAL
    name: str = ""
    hotkey: Hotkey | None = None
    items: list[MenuItem] = Field(default_factory=list)

    @property
    def title(self) -> str:
        """The name, or what to show for a menu without one."""
        return self.name.strip() or UNNAMED_MENU


class MenusConfig(BaseModel):
    """All menus that the user made."""

    menus: list[Menu] = Field(default_factory=list)

    @property
    def titles(self) -> Mapping[str, str]:
        """The titles of the menus, by id."""
        return {menu.id: menu.title for menu in self.menus}

    def menu(self, id: str | None) -> Menu | None:
        """The menu with ``id``, if there still is one."""
        return next((menu for menu in self.menus if menu.id == id), None)


HOTKEYS_SECTION = "hotkeys"


type TextAction = ChatCommand | PasteText
"""What a text hotkey does. The hotkeys of tools and menus are set on them."""

TEXT_ACTIONS = ("chat", "paste")
"""The kinds of `TextAction`."""


class TextHotkey(BaseModel):
    """A hotkey that the user added, which sends a chat command or pastes a text."""

    id: str = Field(default_factory=lambda: uuid4().hex)
    """Tells the hotkeys apart, e.g. to say which one is in use."""

    label: str = Field(default="", description="Shown instead of the text.")
    action: Annotated[TextAction, Field(discriminator="kind")] = Field(
        default_factory=ChatCommand
    )
    hotkey: Hotkey | None = None

    @property
    def title(self) -> str:
        """The label, or else the start of the text."""
        return self.label.strip() or _shorten(self.action.text)


class TextHotkeysConfig(BaseModel):
    """All text hotkeys that the user added."""

    hotkeys: list[TextHotkey] = Field(default_factory=list)

    @field_validator("hotkeys", mode="before")
    @classmethod
    def _drop_other_actions(cls, hotkeys: Any) -> Any:
        """Leave out hotkeys that use a tool's hotkey or open a menu.

        Before text hotkeys, the user's hotkeys could also do that, which the
        options of the tools and the menus do now.
        """
        if not isinstance(hotkeys, list):
            return hotkeys
        kept = []
        for hotkey in hotkeys:
            kind = _action_kind(hotkey)
            if kind is None or kind in TEXT_ACTIONS:
                kept.append(hotkey)
            else:
                logger.warning(
                    "Left out the hotkey %s, which did what a tool or menu does: "
                    "set it in the options of the tool or the menu.",
                    hotkey.get("hotkey") or "without keys",
                )
        return kept


def _action_kind(hotkey: Any) -> str | None:
    """The kind of action of a saved hotkey, if it says one."""
    if not isinstance(hotkey, dict):
        return None
    action = hotkey.get("action")
    return action.get("kind") if isinstance(action, dict) else None
