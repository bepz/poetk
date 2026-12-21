from collections.abc import Callable

import pytest
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QComboBox, QKeySequenceEdit, QLineEdit
from pytestqt.qtbot import QtBot

from poetk.actions import Action
from poetk.app.menus.config import (
    ChatCommand,
    CustomHotkey,
    CustomHotkeysConfig,
    OpenMenu,
    PasteText,
    UseHotkey,
)
from poetk.app.menus.custom_hotkeys_editor import (
    NO_KEY,
    CustomHotkeyEditor,
    CustomHotkeysEditor,
)
from poetk.app.menus.item_fields import EMPTY

HIDEOUT = CustomHotkey(id="hideout", hotkey="F5", action=ChatCommand(text="/hideout"))
MAPS = CustomHotkey(id="maps", label="Maps", action=PasteText(text="waystone"))

ACTIONS = [Action("stats.reset", "Stats", "Reset", lambda: None)]


@pytest.fixture
def make_editor(qtbot: QtBot) -> Callable[..., CustomHotkeysEditor]:
    def make(*hotkeys: CustomHotkey) -> CustomHotkeysEditor:
        editor = CustomHotkeysEditor(hotkeys, ACTIONS)
        qtbot.addWidget(editor)
        editor.show()
        return editor

    return make


@pytest.fixture
def editor(make_editor: Callable[..., CustomHotkeysEditor]) -> CustomHotkeysEditor:
    """An editor of F5 for /hideout, and of a hotkey without keys that pastes."""
    return make_editor(HIDEOUT, MAPS)


def hotkeys(editor: CustomHotkeysEditor) -> list[CustomHotkey]:
    """The hotkeys as the user edited them."""
    return CustomHotkeysConfig.model_validate(editor.values).hotkeys


def current(editor: CustomHotkeysEditor) -> CustomHotkeyEditor:
    assert editor.current is not None
    return editor.current


def titles(editor: CustomHotkeysEditor) -> list[str]:
    return [editor.list.item(row).text() for row in range(editor.list.count())]


def press(hotkey: CustomHotkeyEditor, keys: str) -> None:
    recorder = hotkey.findChild(QKeySequenceEdit)
    assert recorder is not None
    recorder.setKeySequence(QKeySequence(keys))


def enter(field: QLineEdit, text: str) -> None:
    field.setText(text)
    field.textEdited.emit(text)


def choose(choices: QComboBox, text: str) -> None:
    row = choices.findText(text)
    choices.setCurrentIndex(row)
    choices.activated.emit(row)


def test_unedited_hotkeys_stay_the_same(editor: CustomHotkeysEditor) -> None:
    assert hotkeys(editor) == [HIDEOUT, MAPS]


def test_list_shows_the_keys_and_what_they_do(editor: CustomHotkeysEditor) -> None:
    assert titles(editor) == ["F5: /hideout", f"{NO_KEY}: Maps"]


def test_new_hotkey_can_be_set_and_filled(editor: CustomHotkeysEditor) -> None:
    editor.new.click()
    assert titles(editor)[-1] == f"{NO_KEY}: {EMPTY}"

    press(current(editor), "F6")
    enter(current(editor).fields.text, "/kingsmarch")

    assert titles(editor)[-1] == "F6: /kingsmarch"
    new = hotkeys(editor)[-1]
    assert new.hotkey == "F6"
    assert new.action == ChatCommand(text="/kingsmarch")


def test_hotkey_can_use_a_hotkey_of_a_tool(editor: CustomHotkeysEditor) -> None:
    choose(current(editor).fields.action, "  Reset")

    assert hotkeys(editor)[0].action == UseHotkey(id="stats.reset", title="Reset")
    assert titles(editor)[0] == "F5: Reset"


@pytest.mark.parametrize(("deleted", "left"), [(0, MAPS), (1, HIDEOUT)])
def test_delete_removes_the_selected_hotkey(
    editor: CustomHotkeysEditor, deleted: int, left: CustomHotkey
) -> None:
    editor.list.setCurrentRow(deleted)

    editor.delete.click()

    assert hotkeys(editor) == [left]
    assert current(editor).id == left.id


def test_without_hotkeys_a_hint_says_what_they_are_for(
    make_editor: Callable[..., CustomHotkeysEditor],
) -> None:
    editor = make_editor()
    assert editor.hint.isVisible()
    assert not editor.delete.isEnabled()

    editor.new.click()

    assert not editor.hint.isVisible()
    assert editor.delete.isEnabled()


def test_hotkey_problems_show_on_their_hotkey(editor: CustomHotkeysEditor) -> None:
    editor.show_hotkey_problems({"maps": "In use."})
    assert not current(editor).problem.isVisible()

    editor.select("maps")
    assert current(editor).problem.isVisible()
    assert current(editor).problem.text() == "In use."

    editor.show_hotkey_problems({})
    assert not current(editor).problem.isVisible()


def test_follows_the_actions_of_the_tools(editor: CustomHotkeysEditor) -> None:
    editor.show_actions([])
    action = current(editor).fields.action
    assert action.findText("  Reset") == -1

    editor.show_actions(ACTIONS)
    assert action.findText("  Reset") != -1


def test_follows_the_names_of_the_menus(
    make_editor: Callable[..., CustomHotkeysEditor],
) -> None:
    editor = make_editor(CustomHotkey(hotkey="F2", action=OpenMenu(menu="main")))
    editor.show_menus({"main": "Main"})
    assert titles(editor) == ["F2: Main"]

    editor.show_menus({"main": "Trade"})
    assert titles(editor) == ["F2: Trade"]
    assert current(editor).fields.menu.currentText() == "Trade"

    editor.new.click()
    choose(current(editor).fields.action, "Open menu")
    assert current(editor).fields.menu.findText("Trade") != -1


def test_recording_a_hotkey_is_reported(qtbot: QtBot) -> None:
    recording: list[bool] = []
    editor = CustomHotkeysEditor([HIDEOUT], [], on_recording=recording.append)
    qtbot.addWidget(editor)
    editor.show()
    editor.activateWindow()

    recorder = current(editor).findChild(QKeySequenceEdit)
    assert recorder is not None
    recorder.findChildren(QLineEdit)[0].setFocus()
    qtbot.waitUntil(lambda: recording == [True])
    current(editor).fields.label.setFocus()

    qtbot.waitUntil(lambda: recording == [True, False])
