from collections.abc import Callable

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QComboBox, QLineEdit
from pytestqt.qtbot import QtBot

from poetk import theme
from poetk.app.menus.config import (
    ChatCommand,
    PasteText,
    TextHotkey,
    TextHotkeysConfig,
)
from poetk.app.menus.item_fields import EMPTY
from poetk.app.menus.text_hotkeys_editor import (
    INDENT,
    LABEL_GAP,
    TextHotkeyEditor,
    TextHotkeysEditor,
)

HIDEOUT = TextHotkey(id="hideout", hotkey="F5", action=ChatCommand(text="/hideout"))
MAPS = TextHotkey(id="maps", label="Maps", action=PasteText(text="waystone"))


@pytest.fixture
def make_editor(qtbot: QtBot) -> Callable[..., TextHotkeysEditor]:
    def make(*hotkeys: TextHotkey) -> TextHotkeysEditor:
        editor = TextHotkeysEditor(hotkeys)
        qtbot.addWidget(editor)
        editor.show()
        return editor

    return make


@pytest.fixture
def editor(make_editor: Callable[..., TextHotkeysEditor]) -> TextHotkeysEditor:
    """An editor of F5 for /hideout, and of a hotkey without keys that pastes."""
    return make_editor(HIDEOUT, MAPS)


def hotkeys(editor: TextHotkeysEditor) -> list[TextHotkey]:
    """The hotkeys as the user edited them."""
    return TextHotkeysConfig.model_validate(editor.values).hotkeys


def current(editor: TextHotkeysEditor) -> TextHotkeyEditor:
    assert editor.current is not None
    return editor.current


def titles(editor: TextHotkeysEditor) -> list[str]:
    return [hotkey.text.text() for hotkey in editor.editors]


def enter(field: QLineEdit, text: str) -> None:
    field.setText(text)
    field.textEdited.emit(text)


def choose(choices: QComboBox, text: str) -> None:
    row = choices.findText(text)
    choices.setCurrentIndex(row)
    choices.activated.emit(row)


def test_unedited_hotkeys_stay_the_same(editor: TextHotkeysEditor) -> None:
    assert hotkeys(editor) == [HIDEOUT, MAPS]


def test_rows_show_what_the_hotkeys_do(editor: TextHotkeysEditor) -> None:
    assert titles(editor) == ["/hideout", "Maps"]
    assert editor.current is None


def test_the_icons_of_the_rows_follow_the_theme(editor: TextHotkeysEditor) -> None:
    before = [hotkey.icon.pixmap().toImage() for hotkey in editor.editors]

    theme._set_current(theme.THEMES[theme.ThemeName.AZURE])

    after = [hotkey.icon.pixmap().toImage() for hotkey in editor.editors]
    assert all(new != old for new, old in zip(after, before, strict=True))


def test_clicking_a_row_opens_its_fields_and_closes_the_others(
    qtbot: QtBot, editor: TextHotkeysEditor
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
    qtbot: QtBot, editor: TextHotkeysEditor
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


def test_hotkeys_only_send_or_paste_a_text(editor: TextHotkeysEditor) -> None:
    action = editor.editors[0].fields.action

    offered = [action.itemText(row) for row in range(action.count())]

    assert offered == ["Chat command", "Paste text"]


@pytest.mark.parametrize(("deleted", "left"), [(0, MAPS), (1, HIDEOUT)])
def test_bin_deletes_its_hotkey(
    editor: TextHotkeysEditor, deleted: int, left: TextHotkey
) -> None:
    editor.editors[deleted].delete.click()

    assert hotkeys(editor) == [left]


def test_without_hotkeys_a_hint_says_what_they_are_for(
    make_editor: Callable[..., TextHotkeysEditor],
) -> None:
    editor = make_editor(HIDEOUT)
    assert not editor.hint.isVisible()

    editor.editors[0].delete.click()
    assert editor.hint.isVisible()

    editor.new.click()
    assert not editor.hint.isVisible()


def test_hotkey_problems_show_in_their_row(editor: TextHotkeysEditor) -> None:
    hideout, maps = editor.editors

    editor.show_hotkey_problems({"maps": "In use."})
    assert not hideout.problem.isVisible()
    assert maps.problem.isVisible()
    assert maps.problem.text() == "In use."

    editor.show_hotkey_problems({})
    assert not maps.problem.isVisible()


def test_labels_get_the_width_they_are_given(editor: TextHotkeysEditor) -> None:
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
    editor = TextHotkeysEditor([HIDEOUT], on_recording=recording.append)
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
    qtbot: QtBot, editor: TextHotkeysEditor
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
    qtbot: QtBot, editor: TextHotkeysEditor
) -> None:
    hideout = editor.editors[0]

    editor.show_hotkey_problems({"hideout": "In use."})

    qtbot.waitUntil(lambda: hideout.row.height() >= hideout.recorder.height())
    assert hideout.row.y() == hideout.recorder.mapTo(hideout, QPoint(0, 0)).y()
