from collections.abc import Callable

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QComboBox, QLineEdit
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
    INDENT,
    LABEL_GAP,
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
    return [hotkey.text.text() for hotkey in editor.editors]


def enter(field: QLineEdit, text: str) -> None:
    field.setText(text)
    field.textEdited.emit(text)


def choose(choices: QComboBox, text: str) -> None:
    row = choices.findText(text)
    choices.setCurrentIndex(row)
    choices.activated.emit(row)


def test_unedited_hotkeys_stay_the_same(editor: CustomHotkeysEditor) -> None:
    assert hotkeys(editor) == [HIDEOUT, MAPS]


def test_rows_show_what_the_hotkeys_do(editor: CustomHotkeysEditor) -> None:
    assert titles(editor) == ["/hideout", "Maps"]
    assert editor.current is None


def test_clicking_a_row_opens_its_fields_and_closes_the_others(
    qtbot: QtBot, editor: CustomHotkeysEditor
) -> None:
    hideout, maps = editor.editors

    qtbot.mouseClick(hideout.row, Qt.MouseButton.LeftButton)
    assert editor.current is hideout
    assert hideout.fields.isVisible()

    qtbot.mouseClick(maps.row, Qt.MouseButton.LeftButton)
    assert editor.current is maps
    assert not hideout.fields.isVisible()

    qtbot.mouseClick(maps.row, Qt.MouseButton.LeftButton)
    assert editor.current is None


def test_new_hotkey_records_its_keys_and_can_be_filled(
    qtbot: QtBot, editor: CustomHotkeysEditor
) -> None:
    editor.activateWindow()
    editor.new.click()
    new = current(editor)
    assert new is editor.editors[-1]
    assert new.text.text() == EMPTY
    qtbot.waitUntil(new.recorder.hasFocus)

    new.recorder.setKeySequence(QKeySequence("F6"))
    enter(new.fields.text, "/kingsmarch")

    assert new.text.text() == "/kingsmarch"
    assert hotkeys(editor)[-1].hotkey == "F6"
    assert hotkeys(editor)[-1].action == ChatCommand(text="/kingsmarch")


def test_hotkey_can_use_a_hotkey_of_a_tool(editor: CustomHotkeysEditor) -> None:
    editor.select("hideout")

    choose(current(editor).fields.action, "  Reset")

    assert hotkeys(editor)[0].action == UseHotkey(id="stats.reset", title="Reset")
    assert titles(editor)[0] == "Reset"


@pytest.mark.parametrize(("deleted", "left"), [(0, MAPS), (1, HIDEOUT)])
def test_bin_deletes_its_hotkey(
    editor: CustomHotkeysEditor, deleted: int, left: CustomHotkey
) -> None:
    editor.editors[deleted].delete.click()

    assert hotkeys(editor) == [left]


def test_without_hotkeys_a_hint_says_what_they_are_for(
    make_editor: Callable[..., CustomHotkeysEditor],
) -> None:
    editor = make_editor(HIDEOUT)
    assert not editor.hint.isVisible()

    editor.editors[0].delete.click()
    assert editor.hint.isVisible()

    editor.new.click()
    assert not editor.hint.isVisible()


def test_hotkey_problems_show_in_their_row(editor: CustomHotkeysEditor) -> None:
    hideout, maps = editor.editors

    editor.show_hotkey_problems({"maps": "In use."})
    assert not hideout.problem.isVisible()
    assert maps.problem.isVisible()
    assert maps.problem.text() == "In use."

    editor.show_hotkey_problems({})
    assert not maps.problem.isVisible()


def test_follows_the_actions_of_the_tools(editor: CustomHotkeysEditor) -> None:
    action = editor.editors[0].fields.action

    editor.show_actions([])
    assert action.findText("  Reset") == -1

    editor.show_actions(ACTIONS)
    assert action.findText("  Reset") != -1


def test_follows_the_names_of_the_menus(
    make_editor: Callable[..., CustomHotkeysEditor],
) -> None:
    editor = make_editor(CustomHotkey(hotkey="F2", action=OpenMenu(menu="main")))
    editor.show_menus({"main": "Main"})
    assert titles(editor) == ["Main"]

    editor.show_menus({"main": "Trade"})
    assert titles(editor) == ["Trade"]
    assert editor.editors[0].fields.menu.currentText() == "Trade"

    editor.new.click()
    choose(current(editor).fields.action, "Open menu")
    assert current(editor).fields.menu.findText("Trade") != -1


def test_labels_get_the_width_they_are_given(editor: CustomHotkeysEditor) -> None:
    assert editor.label_width is None

    editor.label_width = 150
    editor.new.click()

    for hotkey in editor.editors:
        assert hotkey.row.width() == 150
        assert hotkey.fields.form.labelForField(hotkey.fields.text).width() == (
            150 - INDENT
        )


def test_recording_a_hotkey_is_reported(qtbot: QtBot) -> None:
    recording: list[bool] = []
    editor = CustomHotkeysEditor([HIDEOUT], [], on_recording=recording.append)
    qtbot.addWidget(editor)
    editor.show()
    editor.activateWindow()
    hideout = editor.editors[0]
    editor.select(hideout.id)

    hideout.recorder.findChildren(QLineEdit)[0].setFocus()
    qtbot.waitUntil(lambda: recording == [True])
    hideout.fields.label.setFocus()

    qtbot.waitUntil(lambda: recording == [True, False])


def test_bin_is_as_tall_as_the_keys_and_apart_from_them(
    qtbot: QtBot, editor: CustomHotkeysEditor
) -> None:
    hideout = editor.editors[0]
    field = hideout.recorder
    bin = hideout.delete

    def field_right() -> int:
        return field.mapTo(hideout, field.rect().topRight()).x()

    qtbot.waitUntil(lambda: bin.height() == field.height())
    assert bin.mapTo(hideout, bin.rect().topLeft()).y() == (
        field.mapTo(hideout, field.rect().topLeft()).y()
    )
    assert bin.x() - field_right() - 1 == LABEL_GAP


def test_what_it_does_stays_next_to_the_keys_with_a_problem(
    qtbot: QtBot, editor: CustomHotkeysEditor
) -> None:
    hideout = editor.editors[0]

    editor.show_hotkey_problems({"hideout": "In use."})

    qtbot.waitUntil(lambda: hideout.row.height() >= hideout.recorder.height())
    assert hideout.row.y() == hideout.recorder.mapTo(hideout, QPoint(0, 0)).y()
