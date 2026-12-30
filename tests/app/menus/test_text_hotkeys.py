import logging

import pytest

from poetk.actions import Actions
from poetk.app.hotkey import GlobalHotkeys
from poetk.app.menus import runner
from poetk.app.menus.config import (
    HOTKEYS_SECTION,
    MENUS_SECTION,
    ChatCommand,
    MenusConfig,
    PasteText,
    TextHotkey,
    TextHotkeysConfig,
)
from poetk.app.menus.runner import Menus
from poetk.app.menus.text_hotkeys import TextHotkeys
from poetk.config import ConfigStore
from poetk.overlay import Overlay
from tests.app.conftest import FakeHotkeyBackend

HIDEOUT = TextHotkey(id="hideout", hotkey="F5", action=ChatCommand(text="/hideout"))


@pytest.fixture
def written(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    """What the hotkeys wrote into the game, and where."""
    written: list[tuple[str, str]] = []
    monkeypatch.setattr(
        runner, "write_to_chat", lambda text: written.append(("chat", text))
    )
    monkeypatch.setattr(
        runner, "paste_text", lambda text: written.append(("field", text))
    )
    return written


@pytest.fixture
def hotkeys() -> GlobalHotkeys:
    return GlobalHotkeys()


@pytest.fixture
def actions() -> Actions:
    return Actions()


@pytest.fixture
def menus(
    config_store: ConfigStore,
    overlay: Overlay,
    hotkeys: GlobalHotkeys,
    actions: Actions,
) -> Menus:
    section = config_store.register(MENUS_SECTION, MenusConfig)
    menus = Menus(section, overlay, hotkeys, actions)
    menus.start()
    return menus


@pytest.fixture
def text_hotkeys(
    config_store: ConfigStore, hotkeys: GlobalHotkeys, menus: Menus
) -> TextHotkeys:
    section = config_store.register(HOTKEYS_SECTION, TextHotkeysConfig)
    text_hotkeys = TextHotkeys(section, hotkeys, menus)
    text_hotkeys.start()
    return text_hotkeys


@pytest.fixture
def windows(
    text_hotkeys: TextHotkeys, hotkey_backends: list[FakeHotkeyBackend]
) -> FakeHotkeyBackend:
    return hotkey_backends[0]


def set_up(text_hotkeys: TextHotkeys, *hotkeys: TextHotkey) -> None:
    text_hotkeys.section.update(TextHotkeysConfig(hotkeys=list(hotkeys)))


def test_hotkey_writes_into_the_chat(
    text_hotkeys: TextHotkeys,
    windows: FakeHotkeyBackend,
    written: list[tuple[str, str]],
) -> None:
    set_up(text_hotkeys, HIDEOUT)

    windows.press("F5")

    assert written == [("chat", "/hideout")]


def test_hotkey_pastes_text(
    text_hotkeys: TextHotkeys,
    windows: FakeHotkeyBackend,
    written: list[tuple[str, str]],
) -> None:
    set_up(text_hotkeys, TextHotkey(hotkey="F6", action=PasteText(text="maps")))

    windows.press("F6")

    assert written == [("field", "maps")]


SAVED_HIDEOUT = {"hotkey": "F5", "action": {"kind": "chat", "text": "/hideout"}}


@pytest.mark.parametrize(
    "action",
    [
        {"kind": "hotkey", "id": "stats.reset", "title": "Reset"},
        {"kind": "menu", "menu": "main"},
    ],
    ids=["hotkey of a tool", "menu"],
)
def test_saved_hotkeys_that_do_what_tools_or_menus_do_are_dropped(
    caplog: pytest.LogCaptureFixture, action: dict[str, str]
) -> None:
    saved = {"hotkeys": [{"hotkey": "F7", "action": action}, SAVED_HIDEOUT]}

    config = TextHotkeysConfig.model_validate(saved)

    assert [hotkey.action.kind for hotkey in config.hotkeys] == ["chat"]
    assert [record.levelname for record in caplog.records] == ["WARNING"]
    assert "F7" in caplog.text


def test_text_hotkeys_dont_do_what_tools_do() -> None:
    with pytest.raises(ValueError, match="kind"):
        TextHotkey.model_validate(
            {"action": {"kind": "hotkey", "id": "stats.reset", "title": "Reset"}}
        )


@pytest.mark.parametrize(
    "unfinished",
    [
        TextHotkey(action=ChatCommand(text="/hideout")),
        TextHotkey(hotkey="F5", action=ChatCommand()),
    ],
    ids=["without keys", "without text"],
)
def test_unfinished_hotkeys_are_left_out(
    text_hotkeys: TextHotkeys,
    windows: FakeHotkeyBackend,
    unfinished: TextHotkey,
) -> None:
    set_up(text_hotkeys, unfinished)

    assert windows.shortcuts == {}


def test_changed_hotkeys_replace_the_old_ones(
    text_hotkeys: TextHotkeys,
    windows: FakeHotkeyBackend,
    written: list[tuple[str, str]],
) -> None:
    set_up(text_hotkeys, HIDEOUT)

    set_up(text_hotkeys, HIDEOUT.model_copy(update={"hotkey": "F6"}))

    windows.press("F5")
    windows.press("F6")
    assert written == [("chat", "/hideout")]


def test_hotkey_in_use_is_reported_until_it_is_free(
    text_hotkeys: TextHotkeys,
    hotkeys: GlobalHotkeys,
    caplog: pytest.LogCaptureFixture,
) -> None:
    remove = hotkeys.add("F5", lambda: None)

    with caplog.at_level(logging.WARNING):
        set_up(text_hotkeys, HIDEOUT)

    assert set(text_hotkeys.hotkey_problems) == {"hideout"}
    assert "F5" in caplog.text

    remove()
    text_hotkeys.set_hotkeys()
    assert text_hotkeys.hotkey_problems == {}
