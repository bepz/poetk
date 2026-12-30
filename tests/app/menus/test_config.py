import pytest
from pydantic import ValidationError

from poetk.app.menus.config import (
    DELETED_MENU,
    TITLE_LENGTH,
    UNNAMED_MENU,
    ChatCommand,
    Menu,
    MenuItem,
    MenusConfig,
    OpenMenu,
    PasteText,
    UseHotkey,
)
from poetk.chat import Chat

RESET = UseHotkey(id="stats.reset", title="Reset")
WHISPER = ChatCommand(chat=Chat.WHISPER, recipient="Exile", text="hi")


@pytest.mark.parametrize(
    ("item", "title"),
    [
        (MenuItem(action=ChatCommand(text="/hideout")), "/hideout"),
        (MenuItem(action=PasteText(text="first line\nsecond line")), "first line"),
        (MenuItem(action=PasteText(text="x" * 40)), "x" * (TITLE_LENGTH - 1) + "…"),
        (MenuItem(label=" Kick ", action=ChatCommand(text="/kick Exile")), "Kick"),
        (MenuItem(), ""),
        (MenuItem(action=RESET), "Reset"),
        (MenuItem(action=OpenMenu(menu="trade")), "Trade"),
        (MenuItem(action=OpenMenu(menu="gone")), DELETED_MENU),
        (MenuItem(action=OpenMenu()), ""),
    ],
    ids=[
        "command",
        "first line",
        "long text",
        "label",
        "empty",
        "hotkey",
        "menu",
        "deleted menu",
        "no menu",
    ],
)
def test_title_is_the_label_or_what_the_item_does(item: MenuItem, title: str) -> None:
    assert item.title({"trade": "Trade"}) == title


@pytest.mark.parametrize(
    ("command", "message"),
    [
        (ChatCommand(text=" hi "), "hi"),
        (ChatCommand(chat=Chat.GLOBAL, text="hi"), "#hi"),
        (ChatCommand(chat=Chat.TRADE, text="hi"), "$hi"),
        (ChatCommand(chat=Chat.PARTY, text="hi"), "%hi"),
        (ChatCommand(chat=Chat.GUILD, text="hi"), "&hi"),
        (WHISPER, "@Exile hi"),
        (WHISPER.model_copy(update={"recipient": "@Exile "}), "@Exile hi"),
        (WHISPER.model_copy(update={"recipient": " "}), ""),
        (ChatCommand(chat=Chat.GLOBAL, text="/hideout"), "/hideout"),
        (ChatCommand(chat=Chat.GLOBAL), ""),
    ],
    ids=[
        "local",
        "global",
        "trade",
        "party",
        "guild",
        "whisper",
        "recipient with prefix",
        "no recipient",
        "command",
        "empty",
    ],
)
def test_message_has_the_prefix_of_its_chat(command: ChatCommand, message: str) -> None:
    assert command.message == message
    assert command.is_complete == bool(message)


def test_menu_without_a_name_has_a_title() -> None:
    assert Menu(name=" Trade ").title == "Trade"
    assert Menu(name=" ").title == UNNAMED_MENU


def test_menus_are_the_same_after_saving() -> None:
    trade = Menu(name="Trade", items=[MenuItem(action=WHISPER), MenuItem(action=RESET)])
    main = Menu(
        name="Main",
        hotkey="F2",
        items=[
            MenuItem(label="Trade", action=OpenMenu(menu=trade.id)),
            MenuItem(action=PasteText(text="maps")),
        ],
    )
    config = MenusConfig(menus=[main, trade])

    assert MenusConfig.model_validate_json(config.model_dump_json()) == config
    assert config.titles == {main.id: "Main", trade.id: "Trade"}


def test_unknown_menu_types_are_invalid() -> None:
    with pytest.raises(ValidationError):
        Menu.model_validate({"type": "unknown"})
