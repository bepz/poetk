import logging
import os
import sys
from collections.abc import Callable

import pytest
from PySide6.QtGui import QGuiApplication, QScreen
from pytestqt.qtbot import QtBot

from poetk.app import game_focus
from poetk.app.game_focus import GameFocus, overlay_visibility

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
def test_game_shows_overlay(executable: str) -> None:
    assert overlay_visibility(OTHER_PROCESS, executable) is True


@pytest.mark.parametrize(
    "executable", [r"C:\Windows\explorer.exe", r"C:\Tools\poe-helper.exe", ""]
)
def test_other_programs_hide_overlay(executable: str) -> None:
    assert overlay_visibility(OTHER_PROCESS, executable) is False


def test_poetk_itself_leaves_overlay_as_it_is() -> None:
    # E.g. the tray menu: opening it from the desktop mustn't show the overlay.
    assert overlay_visibility(os.getpid(), sys.executable) is None


def test_no_backend_outside_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")

    assert create_backend(lambda focused: None) is None


def test_counts_as_focused_without_backend(qtbot: QtBot) -> None:
    assert GameFocus().focused


def test_returning_to_the_game_without_backend_does_nothing(qtbot: QtBot) -> None:
    GameFocus().return_to_game()


def test_game_screen_is_unknown_without_backend(qtbot: QtBot) -> None:
    assert GameFocus().screen is None


class FakeBackend:
    def __init__(self, screen: QScreen | None = None) -> None:
        self.returned_to_game = 0
        self.screen = screen

    def return_to_game(self) -> None:
        self.returned_to_game += 1

    def game_screen(self) -> QScreen | None:
        return self.screen


def test_finds_the_game_screen_through_the_backend(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    screen = QGuiApplication.primaryScreen()
    backend = FakeBackend(screen)
    monkeypatch.setattr(game_focus, "_create_backend", lambda on_change: backend)

    assert GameFocus().screen is screen


def test_returns_to_the_game_through_the_backend(
    qtbot: QtBot, monkeypatch: pytest.MonkeyPatch
) -> None:
    backend = FakeBackend()
    monkeypatch.setattr(game_focus, "_create_backend", lambda on_change: backend)

    GameFocus().return_to_game()

    assert backend.returned_to_game == 1


class TestWithBackend:
    @pytest.fixture
    def report(self, monkeypatch: pytest.MonkeyPatch) -> Callable[[bool | None], None]:
        """Lets the test report foreground changes like the backend does."""
        reporters: list[Callable[[bool | None], None]] = []

        def create(on_change: Callable[[bool | None], None]) -> object:
            reporters.append(on_change)
            return FakeBackend()

        monkeypatch.setattr(game_focus, "_create_backend", create)
        return lambda focused: reporters[-1](focused)

    def test_reports_changes(
        self, qtbot: QtBot, report: Callable[[bool | None], None]
    ) -> None:
        focus = GameFocus()
        changes: list[bool] = []
        focus.changed.connect(changes.append)

        report(False)
        report(True)

        assert changes == [False, True]
        assert focus.focused

    def test_logs_changes(
        self,
        qtbot: QtBot,
        report: Callable[[bool | None], None],
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        GameFocus()
        caplog.set_level(logging.INFO, logger=game_focus.__name__)

        report(False)
        report(False)
        report(True)

        assert caplog.messages == ["The game lost focus.", "The game got focus."]

    def test_ignores_repeated_state(
        self, qtbot: QtBot, report: Callable[[bool | None], None]
    ) -> None:
        focus = GameFocus()
        changes: list[bool] = []
        focus.changed.connect(changes.append)

        report(True)
        report(False)
        report(False)

        assert changes == [False]
        assert not focus.focused

    def test_poetk_windows_keep_the_current_state(
        self, qtbot: QtBot, report: Callable[[bool | None], None]
    ) -> None:
        focus = GameFocus()
        changes: list[bool] = []
        focus.changed.connect(changes.append)

        report(False)
        report(None)

        assert changes == [False]
        assert not focus.focused
