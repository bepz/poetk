import pytest
from pytestqt.qtbot import QtBot

from poetk.timer import Timer


@pytest.fixture
def calls() -> list[None]:
    return []


def test_starts_stopped(qapp: object, calls: list[None]) -> None:
    timer = Timer(0.25, lambda: calls.append(None))

    assert not timer.is_running
    assert timer.seconds == 0.25


def test_calls_again_and_again(qtbot: QtBot, calls: list[None]) -> None:
    timer = Timer(0.01, lambda: calls.append(None))

    timer.start()

    qtbot.waitUntil(lambda: len(calls) >= 3)
    assert timer.is_running


def test_calls_once_without_repeat(qtbot: QtBot, calls: list[None]) -> None:
    timer = Timer(0.01, lambda: calls.append(None), repeat=False)

    timer.start()

    qtbot.waitUntil(lambda: calls == [None])
    qtbot.wait(50)
    assert calls == [None]
    assert not timer.is_running


def test_stopped_timer_doesnt_call(qtbot: QtBot, calls: list[None]) -> None:
    timer = Timer(0.01, lambda: calls.append(None))
    timer.start()

    timer.stop()

    qtbot.wait(50)
    assert calls == []
    assert not timer.is_running


def test_waits_as_long_as_it_is_told_from_then_on(
    qtbot: QtBot, calls: list[None]
) -> None:
    timer = Timer(60, lambda: calls.append(None))
    timer.start()

    timer.seconds = 0.01

    qtbot.waitUntil(lambda: len(calls) >= 1)
    assert timer.seconds == 0.01
