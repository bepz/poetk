import os
import sys
from collections.abc import Callable

import pytest
from pytestqt.qtbot import QtBot

from poetk.app import game_focus
from poetk.app.game_focus import GameFocus, keeps_overlay_visible

# The original, before the autouse fixture in conftest.py replaces it.
create_backend = game_focus._create_backend

OTHER_PROCESS = os.getpid() + 1


@pytest.mark.parametrize(
    "executable",
    [
        r"C:\Program Files (x86)\Grinding Gear Games\Path of Exile 2\PathOfExile.exe",
        r"D:\Steam\steamapps\common\Path of Exile 2\PathOfExileSteam.exe",
        r"C:\Games\Path of Exile\PathOfExile_x64.exe",
    ],
)
def test_game_keeps_overlay_visible(executable: str) -> None:
    assert keeps_overlay_visible(OTHER_PROCESS, executable)


@pytest.mark.parametrize(
    "executable", [r"C:\Windows\explorer.exe", r"C:\Tools\poe-helper.exe", ""]
)
def test_other_programs_hide_overlay(executable: str) -> None:
    assert not keeps_overlay_visible(OTHER_PROCESS, executable)


def test_poetk_itself_keeps_overlay_visible() -> None:
    assert keeps_overlay_visible(os.getpid(), sys.executable)


def test_no_backend_outside_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")

    assert create_backend(lambda focused: None) is None


def test_counts_as_focused_without_backend(qtbot: QtBot) -> None:
    assert GameFocus().focused


class TestWithBackend:
    @pytest.fixture
    def report(self, monkeypatch: pytest.MonkeyPatch) -> Callable[[bool], None]:
        """Lets the test report foreground changes like the backend does."""
        reporters: list[Callable[[bool], None]] = []

        def create(on_change: Callable[[bool], None]) -> object:
            reporters.append(on_change)
            return object()

        monkeypatch.setattr(game_focus, "_create_backend", create)
        return lambda focused: reporters[-1](focused)

    def test_reports_changes(
        self, qtbot: QtBot, report: Callable[[bool], None]
    ) -> None:
        focus = GameFocus()
        changes: list[bool] = []
        focus.changed.connect(changes.append)

        report(False)
        report(True)

        assert changes == [False, True]
        assert focus.focused

    def test_ignores_repeated_state(
        self, qtbot: QtBot, report: Callable[[bool], None]
    ) -> None:
        focus = GameFocus()
        changes: list[bool] = []
        focus.changed.connect(changes.append)

        report(True)
        report(False)
        report(False)

        assert changes == [False]
        assert not focus.focused
