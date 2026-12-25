from pathlib import Path

import pytest
from pydantic import BaseModel, Field
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QKeySequence
from PySide6.QtWidgets import QKeySequenceEdit, QLabel, QLineEdit, QWidget
from pytestqt.qtbot import QtBot

from poetk import theme
from poetk.app.hotkeys_page import (
    MIN_LABEL_WIDTH,
    TEXT_GROUP,
    TEXT_HEADING,
    HotkeyGroup,
    HotkeysPage,
    hotkey_options,
)
from poetk.app.menus.config import TextHotkey
from poetk.app.menus.text_hotkeys_editor import TextHotkeysEditor
from poetk.hotkeys import Hotkey

ICON = Path(__file__).parents[2] / "src" / "poetk" / "icons" / "hotkey.svg"


class TimerConfig(BaseModel):
    split: Hotkey = Field(default="F1", title="Split", description="Starts a split.")
    reset: Hotkey | None = None
    laps: int = 3


def test_hotkey_options_are_the_options_that_are_hotkeys() -> None:
    assert hotkey_options(TimerConfig) == ["split", "reset"]


@pytest.fixture
def page(qtbot: QtBot) -> HotkeysPage:
    """A page with the hotkeys of a timer, and of a tool with invalid options."""
    page = HotkeysPage(
        [
            HotkeyGroup("timer", "Timer", ICON, TimerConfig(reset="F2")),
            HotkeyGroup("broken", "Broken", None, None, problem="Fix it first."),
        ],
        QLabel("text hotkeys"),
    )
    qtbot.addWidget(page)
    page.resize(400, 120)
    page.show()
    return page


def recorders(page: HotkeysPage) -> list[QKeySequenceEdit]:
    return page.findChildren(QKeySequenceEdit)


def texts(page: HotkeysPage) -> list[str]:
    return [label.text() for label in page.findChildren(QLabel)]


def test_lists_the_groups_then_the_users_hotkeys(page: HotkeysPage) -> None:
    assert page.group_titles == ["Timer", "Broken", TEXT_HEADING]
    assert isinstance(page.text_hotkeys, QLabel)


def test_group_lists_its_hotkeys(page: HotkeysPage) -> None:
    assert {"Split", "Reset"} <= set(texts(page))
    assert [edit.keySequence().toString() for edit in recorders(page)] == ["F1", "F2"]


def test_group_with_invalid_options_says_why(page: HotkeysPage) -> None:
    assert "Fix it first." in texts(page)
    assert page.values_of("broken") == {}


def test_values_are_the_hotkeys_as_edited(page: HotkeysPage) -> None:
    split, reset = recorders(page)
    split.setKeySequence(QKeySequence("F3"))
    reset.clear()

    assert page.values_of("timer") == {"split": "F3", "reset": None}


def test_shows_a_group(page: HotkeysPage) -> None:
    page.show_group(TEXT_GROUP)
    assert page.verticalScrollBar().value() > 0

    page.show_group("timer")
    assert page.verticalScrollBar().value() == 0


def test_recording_a_hotkey_is_reported(qtbot: QtBot) -> None:
    recording: list[bool] = []
    page = HotkeysPage(
        [HotkeyGroup("timer", "Timer", None, TimerConfig())],
        QLineEdit(),
        on_recording=recording.append,
    )
    qtbot.addWidget(page)
    page.show()
    page.activateWindow()

    recorders(page)[0].findChildren(QLineEdit)[0].setFocus()
    qtbot.waitUntil(lambda: recording == [True])
    text_hotkeys = page.text_hotkeys
    assert isinstance(text_hotkeys, QWidget)
    text_hotkeys.setFocus()

    qtbot.waitUntil(lambda: recording == [True, False])


def test_fields_of_all_groups_line_up(qtbot: QtBot) -> None:
    class ShortConfig(BaseModel):
        go: Hotkey = "F4"

    page = HotkeysPage(
        [
            HotkeyGroup("timer", "Timer", None, TimerConfig()),
            HotkeyGroup("short", "Short", None, ShortConfig()),
        ],
        QLabel("text hotkeys"),
    )
    qtbot.addWidget(page)
    page.show()

    lefts = {edit.mapTo(page, edit.rect().topLeft()).x() for edit in recorders(page)}
    assert len(lefts) == 1


def headings(page: HotkeysPage) -> list[QWidget]:
    return page.findChildren(QWidget, "groupHeading")


def test_clicking_a_heading_folds_and_unfolds_its_group(
    qtbot: QtBot, page: HotkeysPage
) -> None:
    timer = headings(page)[0]

    qtbot.mouseClick(timer, Qt.MouseButton.LeftButton)
    assert page.is_folded("timer")
    assert all(not edit.isVisible() for edit in recorders(page))

    qtbot.mouseClick(timer, Qt.MouseButton.LeftButton)
    assert not page.is_folded("timer")
    assert all(edit.isVisible() for edit in recorders(page))


def test_right_click_leaves_a_group_as_it_is(qtbot: QtBot, page: HotkeysPage) -> None:
    qtbot.mouseClick(headings(page)[0], Qt.MouseButton.RightButton)

    assert not page.is_folded("timer")


@pytest.mark.parametrize("key", [Qt.Key.Key_Space, Qt.Key.Key_Return])
def test_keys_fold_a_group_too(qtbot: QtBot, page: HotkeysPage, key: Qt.Key) -> None:
    timer = headings(page)[0]

    qtbot.keyClick(timer, Qt.Key.Key_A)
    assert not page.is_folded("timer")
    qtbot.keyClick(timer, key)
    assert page.is_folded("timer")


def icons(page: HotkeysPage) -> list[QImage]:
    """The icons on the page: the chevrons of the three groups and two icons."""
    return [
        label.pixmap().toImage()
        for label in page.findChildren(QLabel)
        if not label.pixmap().isNull()
    ]


def test_icons_follow_the_theme(page: HotkeysPage) -> None:
    before = icons(page)

    theme._set_current(theme.THEMES[theme.ThemeName.AZURE])

    after = icons(page)
    assert len(after) == len(before) == 5
    assert all(new != old for new, old in zip(after, before, strict=True))


def test_folded_group_sums_up_its_hotkeys(page: HotkeysPage) -> None:
    summary = headings(page)[0].findChildren(QLabel)[-1]
    assert not summary.isVisible()

    page.set_folded("timer", True)
    assert summary.isVisible()
    assert summary.text() == "F1, F2"

    split, reset = recorders(page)
    split.clear()
    reset.clear()
    page.set_folded("timer", True)
    assert summary.text() == "2 hotkeys, none set"


def test_folded_group_of_one_hotkey_says_so(qtbot: QtBot) -> None:
    class ShortConfig(BaseModel):
        go: Hotkey | None = None

    page = HotkeysPage([HotkeyGroup("short", "Short", None, ShortConfig())], QLabel())
    qtbot.addWidget(page)

    page.set_folded("short", True)

    assert headings(page)[0].findChildren(QLabel)[-1].text() == "1 hotkey, none set"


def test_text_hotkeys_fold_too(page: HotkeysPage) -> None:
    page.show()

    page.set_folded(TEXT_GROUP, True)

    assert not page.text_hotkeys.isVisible()


def test_showing_a_group_unfolds_it(page: HotkeysPage) -> None:
    page.set_folded("timer", True)

    page.show_group("timer")

    assert not page.is_folded("timer")


def test_text_hotkeys_line_up_with_the_others(qtbot: QtBot) -> None:
    editor = TextHotkeysEditor([TextHotkey(hotkey="F5")])
    page = HotkeysPage([HotkeyGroup("timer", "Timer", None, TimerConfig())], editor)
    qtbot.addWidget(page)
    page.show()

    def lefts() -> set[int]:
        return {edit.mapTo(page, edit.rect().topLeft()).x() for edit in recorders(page)}

    assert editor.label_width is not None
    assert editor.label_width >= MIN_LABEL_WIDTH
    qtbot.waitUntil(lambda: len(lefts()) == 1)  # Once the page is laid out again.


def test_hidden_group_stays_hidden_when_unfolded(page: HotkeysPage) -> None:
    page.set_shown("timer", False)
    assert page.group_titles == ["Broken", TEXT_HEADING]
    assert all(not edit.isVisible() for edit in recorders(page))

    page.set_folded("timer", False)
    assert all(not edit.isVisible() for edit in recorders(page))

    page.set_shown("timer", True)
    assert all(edit.isVisible() for edit in recorders(page))


def test_hidden_group_keeps_its_hotkeys(page: HotkeysPage) -> None:
    page.set_shown("timer", False)

    assert page.values_of("timer") == {"split": "F1", "reset": "F2"}
