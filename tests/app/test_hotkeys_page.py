from pathlib import Path

import pytest
from pydantic import BaseModel, Field
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QKeySequenceEdit, QLabel, QLineEdit, QWidget
from pytestqt.qtbot import QtBot

from poetk.app.hotkeys_page import (
    CUSTOM_GROUP,
    CUSTOM_HEADING,
    HotkeyGroup,
    HotkeysPage,
    hotkey_options,
)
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
        QLabel("custom"),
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
    assert page.group_titles == ["Timer", "Broken", CUSTOM_HEADING]
    assert isinstance(page.custom, QLabel)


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
    page.show_group(CUSTOM_GROUP)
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
    custom = page.custom
    assert isinstance(custom, QWidget)
    custom.setFocus()

    qtbot.waitUntil(lambda: recording == [True, False])


def test_fields_of_all_groups_line_up(qtbot: QtBot) -> None:
    class ShortConfig(BaseModel):
        go: Hotkey = "F4"

    page = HotkeysPage(
        [
            HotkeyGroup("timer", "Timer", None, TimerConfig()),
            HotkeyGroup("short", "Short", None, ShortConfig()),
        ],
        QLabel("custom"),
    )
    qtbot.addWidget(page)
    page.show()

    lefts = {edit.mapTo(page, edit.rect().topLeft()).x() for edit in recorders(page)}
    assert len(lefts) == 1
