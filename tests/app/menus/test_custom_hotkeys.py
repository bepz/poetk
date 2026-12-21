import logging

import pytest
from pytestqt.qtbot import QtBot

from poetk.actions import Action, Actions
from poetk.app.hotkey import GlobalHotkeys
from poetk.app.menus import runner
from poetk.app.menus.config import (
    HOTKEYS_SECTION,
    MENUS_SECTION,
    ChatCommand,
    CustomHotkey,
    CustomHotkeysConfig,
    Menu,
    MenusConfig,
    OpenMenu,
    PasteText,
    UseHotkey,
)
from poetk.app.menus.custom_hotkeys import CustomHotkeys
from poetk.app.menus.runner import ACTION_DELAY_MS, Menus
from poetk.config import ConfigStore
from poetk.overlay import Overlay
from tests.app.conftest import FakeHotkeyBackend

HIDEOUT = CustomHotkey(id="hideout", hotkey="F5", action=ChatCommand(text="/hideout"))


@pytest.fixture
def written(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    """What the hotkeys wrote into the game, and where."""
    written: list[tuple[str, str]] = []
    monkeypatch.setattr(
        runner, "send_to_chat", lambda text: written.append(("chat", text))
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
def custom_hotkeys(
    config_store: ConfigStore, hotkeys: GlobalHotkeys, menus: Menus
) -> CustomHotkeys:
    section = config_store.register(HOTKEYS_SECTION, CustomHotkeysConfig)
    custom_hotkeys = CustomHotkeys(section, hotkeys, menus)
    custom_hotkeys.start()
    return custom_hotkeys


@pytest.fixture
def windows(
    custom_hotkeys: CustomHotkeys, hotkey_backends: list[FakeHotkeyBackend]
) -> FakeHotkeyBackend:
    return hotkey_backends[0]


def set_up(custom_hotkeys: CustomHotkeys, *hotkeys: CustomHotkey) -> None:
    custom_hotkeys.section.update(CustomHotkeysConfig(hotkeys=list(hotkeys)))


def test_hotkey_writes_into_the_chat(
    custom_hotkeys: CustomHotkeys,
    windows: FakeHotkeyBackend,
    written: list[tuple[str, str]],
) -> None:
    set_up(custom_hotkeys, HIDEOUT)

    windows.press("F5")

    assert written == [("chat", "/hideout")]


def test_hotkey_pastes_text(
    custom_hotkeys: CustomHotkeys,
    windows: FakeHotkeyBackend,
    written: list[tuple[str, str]],
) -> None:
    set_up(custom_hotkeys, CustomHotkey(hotkey="F6", action=PasteText(text="maps")))

    windows.press("F6")

    assert written == [("field", "maps")]


def test_hotkey_uses_a_hotkey_of_a_tool(
    qtbot: QtBot,
    custom_hotkeys: CustomHotkeys,
    actions: Actions,
    windows: FakeHotkeyBackend,
) -> None:
    runs: list[str] = []
    actions.add(Action("stats.reset", "Stats", "Reset", lambda: runs.append("Reset")))
    set_up(
        custom_hotkeys,
        CustomHotkey(hotkey="F7", action=UseHotkey(id="stats.reset", title="Reset")),
    )

    windows.press("F7")

    assert runs == []  # Only once the keys of the hotkey are let go.
    qtbot.waitUntil(lambda: runs == ["Reset"], timeout=10 * ACTION_DELAY_MS)


def test_hotkey_opens_a_menu(
    custom_hotkeys: CustomHotkeys, menus: Menus, windows: FakeHotkeyBackend
) -> None:
    menus.section.update(MenusConfig(menus=[Menu(id="main", name="Main")]))
    set_up(custom_hotkeys, CustomHotkey(hotkey="F8", action=OpenMenu(menu="main")))

    windows.press("F8")

    assert menus.radial_menu("main").is_open


def test_hotkey_of_a_deleted_menu_does_nothing(
    custom_hotkeys: CustomHotkeys, windows: FakeHotkeyBackend
) -> None:
    set_up(custom_hotkeys, CustomHotkey(hotkey="F8", action=OpenMenu(menu="gone")))

    windows.press("F8")  # Doesn't raise.


@pytest.mark.parametrize(
    "unfinished",
    [
        CustomHotkey(action=ChatCommand(text="/hideout")),
        CustomHotkey(hotkey="F5", action=ChatCommand()),
    ],
    ids=["without keys", "without text"],
)
def test_unfinished_hotkeys_are_left_out(
    custom_hotkeys: CustomHotkeys,
    windows: FakeHotkeyBackend,
    unfinished: CustomHotkey,
) -> None:
    set_up(custom_hotkeys, unfinished)

    assert windows.shortcuts == {}


def test_changed_hotkeys_replace_the_old_ones(
    custom_hotkeys: CustomHotkeys,
    windows: FakeHotkeyBackend,
    written: list[tuple[str, str]],
) -> None:
    set_up(custom_hotkeys, HIDEOUT)

    set_up(custom_hotkeys, HIDEOUT.model_copy(update={"hotkey": "F6"}))

    windows.press("F5")
    windows.press("F6")
    assert written == [("chat", "/hideout")]


def test_hotkey_in_use_is_reported_until_it_is_free(
    custom_hotkeys: CustomHotkeys,
    hotkeys: GlobalHotkeys,
    caplog: pytest.LogCaptureFixture,
) -> None:
    remove = hotkeys.add("F5", lambda: None)

    with caplog.at_level(logging.WARNING):
        set_up(custom_hotkeys, HIDEOUT)

    assert set(custom_hotkeys.hotkey_problems) == {"hideout"}
    assert "F5" in caplog.text

    remove()
    custom_hotkeys.set_hotkeys()
    assert custom_hotkeys.hotkey_problems == {}
