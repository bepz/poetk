import logging
from collections.abc import Callable

import pytest
from pytestqt.qtbot import QtBot

from poetk.actions import Action, Actions
from poetk.app.hotkey import GlobalHotkeys
from poetk.app.menus import runner
from poetk.app.menus.config import (
    DELETED_MENU,
    MENUS_SECTION,
    ChatCommand,
    Menu,
    MenuItem,
    MenusConfig,
    OpenMenu,
    PasteText,
    UseHotkey,
)
from poetk.app.menus.runner import ACTION_DELAY_MS, NO_ITEMS, Menus
from poetk.config import ConfigStore
from poetk.overlay import Overlay
from poetk.radial_menu import CENTER
from tests.app.conftest import FakeHotkeyBackend

HIDEOUT = MenuItem(action=ChatCommand(text="/hideout"))
MAPS = MenuItem(label="Maps", action=PasteText(text="waystone"))
RESET = MenuItem(action=UseHotkey(id="stats.reset", title="Reset"))


@pytest.fixture
def written(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    """What the menus wrote into the game, and where."""
    written: list[tuple[str, str]] = []
    monkeypatch.setattr(
        runner, "write_to_chat", lambda text: written.append(("chat", text))
    )
    monkeypatch.setattr(
        runner, "paste_text", lambda text: written.append(("field", text))
    )
    return written


@pytest.fixture
def runs() -> list[str]:
    """The titles of the tools' actions that were run."""
    return []


@pytest.fixture
def actions() -> Actions:
    return Actions()


@pytest.fixture
def stop_stats(actions: Actions, runs: list[str]) -> Callable[[], None]:
    """Let a tool offer *Reset*, and return what stops it."""
    return actions.add(
        Action("stats.reset", "Stats", "Reset", lambda: runs.append("Reset"))
    )


@pytest.fixture
def hotkeys() -> GlobalHotkeys:
    return GlobalHotkeys()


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


def show(menus: Menus, *shown: Menu) -> None:
    menus.section.update(MenusConfig(menus=list(shown)))


def choose(menus: Menus, menu: Menu, *items: int) -> None:
    """Open ``menu`` and click ``items`` in the rings that show, one by one."""
    radial_menu = menus.radial_menu(menu.id)
    radial_menu.open()
    for item in items:
        radial_menu._window.click(item)


def shown_labels(menus: Menus, menu: Menu) -> list[str]:
    return [item.label for item in menus.radial_menu(menu.id)._window.shown]


def test_menu_lists_its_items(menus: Menus) -> None:
    menu = Menu(items=[HIDEOUT, MenuItem(), MAPS])

    show(menus, menu)

    assert shown_labels(menus, menu) == ["/hideout", "Maps"]


def test_menu_without_items_says_so(menus: Menus) -> None:
    menu = Menu(items=[MenuItem(action=PasteText())])

    show(menus, menu)

    [item] = menus.radial_menu(menu.id).items
    assert item.label == NO_ITEMS
    assert not item.enabled


def test_chosen_items_write_into_the_game(
    menus: Menus, written: list[tuple[str, str]]
) -> None:
    menu = Menu(items=[HIDEOUT, MAPS])
    show(menus, menu)

    choose(menus, menu, 0)
    choose(menus, menu, 1)

    assert written == [("chat", "/hideout"), ("field", "waystone")]


class TestOpenMenu:
    @pytest.fixture
    def trade(self) -> Menu:
        return Menu(id="trade", name="Trade", items=[HIDEOUT])

    @pytest.fixture
    def main(self, trade: Menu) -> Menu:
        return Menu(
            id="main",
            name="Main",
            items=[MAPS, MenuItem(action=OpenMenu(menu=trade.id))],
        )

    def test_shows_the_items_of_the_other_menu(
        self, menus: Menus, main: Menu, trade: Menu, written: list[tuple[str, str]]
    ) -> None:
        show(menus, main, trade)

        choose(menus, main, 1)
        assert menus.radial_menu(main.id).is_open
        assert shown_labels(menus, main) == ["/hideout"]

        menus.radial_menu(main.id)._window.click(0)
        assert written == [("chat", "/hideout")]

    def test_menus_can_lead_back_to_each_other(
        self, menus: Menus, main: Menu, trade: Menu
    ) -> None:
        trade.items.append(MenuItem(action=OpenMenu(menu=main.id)))
        show(menus, main, trade)

        choose(menus, main, 1, 1)
        assert shown_labels(menus, main) == ["Maps", "Trade"]

        menus.radial_menu(main.id)._window.click(CENTER)
        assert shown_labels(menus, main) == ["/hideout", "Main"]

    def test_deleted_menu_cant_be_chosen(self, menus: Menus, main: Menu) -> None:
        show(menus, main)

        _maps, deleted = menus.radial_menu(main.id).items
        assert deleted.label == DELETED_MENU
        assert not deleted.enabled


class TestToolHotkeys:
    def test_item_runs_the_hotkey_without_a_key(
        self,
        menus: Menus,
        stop_stats: Callable[[], None],
        runs: list[str],
        qtbot: QtBot,
    ) -> None:
        menu = Menu(items=[RESET])
        show(menus, menu)

        choose(menus, menu, 0)

        qtbot.waitUntil(lambda: runs == ["Reset"])

    def test_item_waits_for_a_tool_that_is_off(
        self, menus: Menus, actions: Actions, stop_stats: Callable[[], None]
    ) -> None:
        menu = Menu(items=[RESET])
        show(menus, menu)
        assert menus.radial_menu(menu.id).items[0].enabled

        stop_stats()
        assert not menus.radial_menu(menu.id).items[0].enabled

        actions.add(Action("stats.reset", "Stats", "Reset", lambda: None))
        assert menus.radial_menu(menu.id).items[0].enabled

    def test_tool_that_stops_after_the_choice_is_left_alone(
        self,
        menus: Menus,
        actions: Actions,
        stop_stats: Callable[[], None],
        runs: list[str],
        qtbot: QtBot,
    ) -> None:
        menu = Menu(items=[RESET])
        show(menus, menu)
        actions.add(Action("notes.new", "Notes", "New", lambda: runs.append("New")))

        choose(menus, menu, 0)
        stop_stats()

        qtbot.wait(2 * ACTION_DELAY_MS)
        assert runs == []


class TestHotkeys:
    @pytest.fixture
    def windows(
        self, menus: Menus, hotkey_backends: list[FakeHotkeyBackend]
    ) -> FakeHotkeyBackend:
        return hotkey_backends[0]

    def test_hotkey_opens_its_menu(
        self, menus: Menus, windows: FakeHotkeyBackend
    ) -> None:
        main, trade = Menu(hotkey="F2"), Menu(hotkey="F3")
        show(menus, main, trade)

        windows.press("F3")

        assert menus.radial_menu(trade.id).is_open
        assert not menus.radial_menu(main.id).is_open

    def test_changed_hotkey_replaces_the_old_one(
        self, menus: Menus, windows: FakeHotkeyBackend
    ) -> None:
        menu = Menu(hotkey="F2")
        show(menus, menu)
        show(menus, menu.model_copy(update={"hotkey": "F3"}))

        windows.press("F2")
        assert not menus.radial_menu(menu.id).is_open

        windows.press("F3")
        assert menus.radial_menu(menu.id).is_open

    def test_hotkey_in_use_is_reported_until_it_is_free(
        self,
        menus: Menus,
        hotkeys: GlobalHotkeys,
        windows: FakeHotkeyBackend,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        remove = hotkeys.add("F2", lambda: None)
        menu = Menu(name="Main", hotkey="F2")

        with caplog.at_level(logging.WARNING):
            show(menus, menu)
        assert menus.hotkey_problems == {
            menu.id: "The shortcut 'F2' is already in use."
        }
        assert "'Main'" in caplog.text

        remove()
        menus.set_hotkeys()
        assert menus.hotkey_problems == {}
        windows.press("F2")
        assert menus.radial_menu(menu.id).is_open
