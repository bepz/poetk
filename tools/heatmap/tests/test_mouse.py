import sys
from collections import Counter
from collections.abc import Set

import pytest
from poetk_heatmap.mouse import Recorder, create_mouse
from poetk_heatmap.recording import Button, Recording
from PySide6.QtCore import QPoint, QRect
from pytestqt.qtbot import QtBot

SCREEN = QRect(100, 0, 100, 50)
"""A screen of 10 by 5 cells, right of another one."""


class FakeMouse:
    """A mouse the test moves and clicks."""

    def __init__(self) -> None:
        self.at = QPoint(150, 25)
        self.down: Set[Button] = frozenset()

    def position(self) -> QPoint:
        return self.at

    def pressed(self) -> Set[Button]:
        return self.down


@pytest.fixture
def fake_mouse() -> FakeMouse:
    return FakeMouse()


@pytest.fixture
def recorded() -> list[None]:
    return []


@pytest.fixture
def recorder(qapp: object, fake_mouse: FakeMouse, recorded: list[None]) -> Recorder:
    recorder = Recorder(
        fake_mouse,
        Recording(columns=10, rows=5),
        lambda: SCREEN,
        lambda: recorded.append(None),
    )
    recorder.start()
    return recorder


def test_moves_are_counted_from_the_second_look(
    recorder: Recorder, fake_mouse: FakeMouse, recorded: list[None]
) -> None:
    recorder.sample()
    assert recorded == []

    fake_mouse.at = QPoint(175, 25)
    recorder.sample()

    assert recorder.recording.moves == 1
    assert recorded == [None]


def test_a_press_counts_one_click(recorder: Recorder, fake_mouse: FakeMouse) -> None:
    recorder.sample()

    fake_mouse.down = frozenset({Button.RIGHT})
    recorder.sample()
    recorder.sample()  # Still held: no new click.

    assert recorder.recording.clicks[Button.RIGHT] == Counter({(5, 2): 1})


def test_a_button_held_when_recording_starts_is_no_click(
    recorder: Recorder, fake_mouse: FakeMouse
) -> None:
    recorder.stop()
    fake_mouse.down = frozenset({Button.LEFT})

    recorder.start()
    recorder.sample()

    assert recorder.recording.is_empty


def test_the_mouse_off_the_screen_is_ignored(
    recorder: Recorder, fake_mouse: FakeMouse, recorded: list[None]
) -> None:
    recorder.sample()

    fake_mouse.at = QPoint(20, 25)  # On the other screen.
    recorder.sample()
    fake_mouse.at = QPoint(175, 25)
    recorder.sample()  # Back: no move across the other screen.

    assert recorded == []


def test_recorder_runs_until_stopped(
    recorder: Recorder, fake_mouse: FakeMouse, qtbot: QtBot
) -> None:
    assert recorder.is_running
    qtbot.wait(50)  # It has looked where the mouse is.
    fake_mouse.at = QPoint(110, 5)

    qtbot.waitUntil(lambda: recorder.recording.moves == 1)
    recorder.stop()

    assert not recorder.is_running


def test_without_windows_only_the_cursor_is_read(
    qapp: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys, "platform", "linux")

    system_mouse = create_mouse()

    assert isinstance(system_mouse.position(), QPoint)
    assert system_mouse.pressed() == frozenset()
