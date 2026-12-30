from collections.abc import Callable

import pytest
from PySide6.QtCore import QModelIndex, Qt
from PySide6.QtWidgets import QComboBox, QLineEdit
from pytestqt.qtbot import QtBot

from poetk.actions import Action
from poetk.app.menus.config import (
    DELETED_MENU,
    UNNAMED_MENU,
    ChatCommand,
    Menu,
    MenuItem,
    MenusConfig,
    OpenMenu,
    PasteText,
    UseHotkey,
)
from poetk.app.menus.item_fields import (
    BREADCRUMB_MARK,
    CHOOSE_MENU,
    NO_OTHER_MENU,
)
from poetk.app.menus.page import ItemsEditor, MenuEditor, MenusPage
from poetk.chat import Chat

HIDEOUT = MenuItem(action=ChatCommand(text="/hideout"))
MAPS = MenuItem(label="Maps", action=PasteText(text="waystone"))
RESET = MenuItem(action=UseHotkey(id="stats.reset", title="Reset"))

ACTIONS = [
    Action("timer.finish", "Timer", "Finish", lambda: None),
    Action("stats.reset", "Stats", "Reset", lambda: None),
]


@pytest.fixture
def make_page(qtbot: QtBot) -> Callable[..., MenusPage]:
    def make(*menus: Menu) -> MenusPage:
        page = MenusPage(menus, ACTIONS)
        qtbot.addWidget(page)
        page.show()
        return page

    return make


@pytest.fixture
def page(make_page: Callable[..., MenusPage]) -> MenusPage:
    """A page with a menu *Main*, which has two items, and an empty menu *Trade*."""
    return make_page(
        Menu(id="main", name="Main", hotkey="F2", items=[HIDEOUT, MAPS]),
        Menu(id="trade", name="Trade"),
    )


def menus(page: MenusPage) -> list[Menu]:
    """The menus as the user edited them."""
    return MenusConfig.model_validate(page.values).menus


def editor(page: MenusPage) -> MenuEditor:
    """The editor that shows."""
    assert page.current is not None
    return page.current


def items(page: MenusPage) -> ItemsEditor:
    """The editor of the items that shows."""
    return editor(page).items


def titles(page: MenusPage) -> list[str]:
    return [page.list.item(row).text() for row in range(page.list.count())]


def enter(field: QLineEdit, text: str) -> None:
    """Replace the text of ``field``, like the user does."""
    field.setText(text)
    field.textEdited.emit(text)


def choose(choices: QComboBox, text: str) -> None:
    """Choose ``text`` in ``choices``, like the user does."""
    row = choices.findText(text)
    choices.setCurrentIndex(row)
    choices.activated.emit(row)


def choices(box: QComboBox) -> list[str]:
    return [box.itemText(row) for row in range(box.count())]


class TestMenus:
    def test_unedited_menus_stay_the_same(self, page: MenusPage) -> None:
        assert menus(page) == [
            Menu(id="main", name="Main", hotkey="F2", items=[HIDEOUT, MAPS]),
            Menu(id="trade", name="Trade"),
        ]

    def test_new_menu_can_be_named_and_filled(self, page: MenusPage) -> None:
        page.new.click()
        assert titles(page) == ["Main", "Trade", UNNAMED_MENU]

        enter(editor(page).name, "Crafting")
        items(page).new.click()
        enter(items(page).fields.text, "/hideout")

        assert titles(page) == ["Main", "Trade", "Crafting"]
        assert menus(page)[-1].name == "Crafting"
        assert menus(page)[-1].items == [HIDEOUT]

    def test_selecting_a_menu_shows_it(self, page: MenusPage) -> None:
        page.list.setCurrentRow(1)

        assert editor(page).name.text() == "Trade"
        assert items(page).items == []

    @pytest.mark.parametrize(("deleted", "left"), [(0, "Trade"), (1, "Main")])
    def test_delete_removes_the_selected_menu(
        self, page: MenusPage, deleted: int, left: str
    ) -> None:
        page.list.setCurrentRow(deleted)

        page.delete.click()

        assert titles(page) == [left]
        assert [menu.name for menu in menus(page)] == [left]
        assert editor(page).name.text() == left

    def test_without_menus_a_hint_says_what_they_are_for(self, page: MenusPage) -> None:
        assert not page.hint.isVisible()

        page.delete.click()
        page.delete.click()

        assert menus(page) == []
        assert page.hint.isVisible()
        assert not page.delete.isEnabled()

        page.new.click()
        assert not page.hint.isVisible()
        assert page.delete.isEnabled()

    def test_hotkey_problems_show_on_their_menu(self, page: MenusPage) -> None:
        page.show_hotkey_problems({"trade": "In use."})
        assert not editor(page).problem.isVisible()

        page.select_menu("trade")
        assert editor(page).problem.isVisible()
        assert editor(page).problem.text() == "In use."

        page.show_hotkey_problems({})
        assert not editor(page).problem.isVisible()


class TestItems:
    def test_selecting_an_item_shows_it(self, page: MenusPage) -> None:
        editor = items(page)
        assert editor.fields.text.text() == "/hideout"

        editor.list.setCurrentRow(1)

        assert editor.fields.label.text() == "Maps"
        assert editor.fields.action.currentText() == "Paste text"
        assert editor.fields.text.text() == "waystone"

    def test_new_item_is_a_chat_command(self, page: MenusPage) -> None:
        editor = items(page)

        editor.new.click()

        assert editor.items == [HIDEOUT, MAPS, MenuItem()]
        assert editor.list.item(2).text() == "(empty)"
        assert editor.fields.action.currentText() == "Chat command"
        assert editor.fields.chat.currentText() == "Local"

    def test_edited_label_shows_in_the_list(self, page: MenusPage) -> None:
        enter(items(page).fields.label, "Home")

        assert items(page).list.item(0).text() == "Home"
        assert items(page).items[0].label == "Home"

    def test_delete_removes_the_selected_item(self, page: MenusPage) -> None:
        editor = items(page)

        editor.delete.click()
        assert editor.items == [MAPS]

        editor.delete.click()
        assert editor.items == []
        assert not editor.delete.isEnabled()
        assert not editor.fields.label.isEnabled()

    def test_dragging_reorders_the_items(self, page: MenusPage) -> None:
        editor = items(page)
        assert Qt.ItemFlag.ItemIsDragEnabled in editor.list.item(0).flags()

        editor.list.model().moveRow(QModelIndex(), 1, QModelIndex(), 0)

        assert editor.items == [MAPS, HIDEOUT]

    def test_whisper_asks_for_its_recipient(self, page: MenusPage) -> None:
        editor = items(page)
        assert editor.fields.chat.isVisible()
        assert not editor.fields.recipient.isVisible()

        choose(editor.fields.chat, "Whisper")
        assert editor.fields.recipient.isVisible()
        enter(editor.fields.recipient, "Exile")
        enter(editor.fields.text, "hi")

        assert editor.items[0].action == ChatCommand(
            chat=Chat.WHISPER, recipient="Exile", text="hi"
        )

    def test_pasted_text_has_nothing_to_do_with_the_chat(self, page: MenusPage) -> None:
        editor = items(page)

        choose(editor.fields.action, "Paste text")

        assert editor.items[0].action == PasteText(text="/hideout")
        assert editor.fields.text.isVisible()
        assert not editor.fields.chat.isVisible()
        assert not editor.fields.recipient.isVisible()

    def test_icons_tell_the_actions_apart(
        self, make_page: Callable[..., MenusPage]
    ) -> None:
        opens_menu = MenuItem(action=OpenMenu(menu="trade"))
        page = make_page(Menu(items=[HIDEOUT, MAPS, RESET, opens_menu]))
        shown = [items(page).list.item(row) for row in range(4)]

        assert all(not item.icon().isNull() for item in shown)
        assert len({item.icon().cacheKey() for item in shown}) == 4
        assert len({item.toolTip() for item in shown}) == 4


class TestToolHotkeys:
    def test_hotkeys_are_grouped_by_tool(self, page: MenusPage) -> None:
        assert choices(items(page).fields.action) == [
            "Chat command",
            "Paste text",
            "Open menu",
            "",
            "Stats",
            "  Reset",
            "Timer",
            "  Finish",
        ]

    def test_line_sets_the_hotkeys_apart(self, page: MenusPage) -> None:
        picker = items(page).fields.action
        line = picker.findText("Open menu") + 1

        assert picker.itemData(line, Qt.ItemDataRole.AccessibleDescriptionRole) == (
            "separator"
        )
        flags = picker.model().flags(picker.model().index(line, 0))
        assert Qt.ItemFlag.ItemIsEnabled not in flags

    def test_chosen_hotkey_shows_after_its_tool(self, page: MenusPage) -> None:
        picker = items(page).fields.action
        assert picker.shown_text == "Chat command"

        choose(picker, "  Reset")

        assert picker.shown_text == f"Stats {BREADCRUMB_MARK} Reset"
        assert picker.currentText() == "  Reset"
        assert not picker.grab().isNull()

    def test_chosen_hotkey_needs_no_other_field(self, page: MenusPage) -> None:
        editor = items(page)

        choose(editor.fields.action, "  Reset")

        assert editor.items[0] == RESET
        assert editor.list.item(0).text() == "Reset"
        for field in (
            editor.fields.chat,
            editor.fields.recipient,
            editor.fields.text,
            editor.fields.menu,
        ):
            assert not field.isVisible()

    def test_hotkey_of_a_tool_that_is_off_stays(
        self, make_page: Callable[..., MenusPage]
    ) -> None:
        page = make_page(Menu(items=[HIDEOUT, RESET]))
        editor = items(page)
        editor.list.setCurrentRow(1)
        assert editor.fields.action.currentText() == "  Reset"

        page.show_actions(ACTIONS[:1])
        assert choices(editor.fields.action)[-2:] == ["  Finish", "Reset (tool is off)"]

        page.show_actions([])
        assert choices(editor.fields.action)[-2:] == ["", "Reset (tool is off)"]
        assert editor.fields.action.shown_text == "Reset (tool is off)"
        assert editor.items[1] == RESET

        page.show_actions(ACTIONS)
        assert editor.fields.action.currentText() == "  Reset"


class TestOpenMenu:
    def test_offers_the_other_menus(self, page: MenusPage) -> None:
        editor = items(page)

        choose(editor.fields.action, "Open menu")
        assert choices(editor.fields.menu) == ["Trade"]
        assert editor.fields.menu.currentIndex() == -1
        assert editor.fields.menu.placeholderText() == CHOOSE_MENU
        assert editor.items[0].action == OpenMenu()

        choose(editor.fields.menu, "Trade")
        assert editor.items[0].action == OpenMenu(menu="trade")
        assert editor.list.item(0).text() == "Trade"
        assert not editor.fields.text.isVisible()

    def test_without_other_menus_says_to_make_one(
        self, make_page: Callable[..., MenusPage]
    ) -> None:
        editor = items(make_page(Menu(items=[MenuItem(action=OpenMenu())])))

        assert editor.fields.menu.placeholderText() == NO_OTHER_MENU

    def test_follows_the_names_of_the_menus(self, page: MenusPage) -> None:
        main = items(page)
        choose(main.fields.action, "Open menu")
        choose(main.fields.menu, "Trade")

        page.list.setCurrentRow(1)
        enter(editor(page).name, "Friends")
        assert main.list.item(0).text() == "Friends"
        assert main.fields.menu.currentText() == "Friends"

        page.delete.click()
        assert main.list.item(0).text() == DELETED_MENU
        assert main.fields.menu.currentText() == DELETED_MENU
        assert main.items[0].action == OpenMenu(menu="trade")


def test_recording_a_hotkey_is_reported(qtbot: QtBot) -> None:
    recording: list[bool] = []
    page = MenusPage([Menu(hotkey="F2")], [], on_recording=recording.append)
    qtbot.addWidget(page)
    page.show()
    page.activateWindow()
    hotkey = editor(page)._hotkey.widget

    hotkey.findChildren(QLineEdit)[0].setFocus()
    qtbot.waitUntil(lambda: recording == [True])
    editor(page).name.setFocus()

    qtbot.waitUntil(lambda: recording == [True, False])
