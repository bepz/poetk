import sys

import pytest

from poetk.app import autostart
from poetk.app.autostart import Autostart, stop_starting_with_windows
from poetk.app.autostart import _create_backend as create_backend
from tests.app.conftest import FakeRunKey

COMMAND = r'"C:\Users\me\poetk\current\poetk.exe"'


@pytest.mark.usefixtures("built")
class TestBuiltPoetk:
    def test_is_available(self) -> None:
        assert Autostart().available

    def test_is_off_until_enabled(self) -> None:
        assert not Autostart().enabled

    def test_starts_this_poetk_on_sign_in(self, run_key: FakeRunKey) -> None:
        start = Autostart()

        start.enabled = True

        assert run_key.command == COMMAND
        assert start.enabled

    def test_follows_a_moved_poetk(self, run_key: FakeRunKey) -> None:
        run_key.command = r'"D:\old place\poetk.exe"'
        start = Autostart()
        assert not start.enabled

        start.enabled = True

        assert run_key.command == COMMAND

    def test_can_be_turned_off(self, run_key: FakeRunKey) -> None:
        start = Autostart()
        start.enabled = True

        start.enabled = False

        assert run_key.command is None
        assert not start.enabled

    def test_turning_off_twice_does_nothing(self, run_key: FakeRunKey) -> None:
        start = Autostart()

        start.enabled = False

        assert run_key.command is None


@pytest.mark.usefixtures("built")
def test_uninstalling_stops_starting_with_windows(run_key: FakeRunKey) -> None:
    Autostart().enabled = True

    stop_starting_with_windows("1.0.0")

    assert run_key.command is None


def test_is_not_available_from_source(run_key: FakeRunKey) -> None:
    start = Autostart()

    start.enabled = True

    assert not start.available
    assert not start.enabled
    assert run_key.command is None


def test_no_backend_outside_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")

    assert create_backend() is None


@pytest.mark.usefixtures("built")
def test_is_not_available_off_windows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(autostart, "_create_backend", lambda: None)
    start = Autostart()

    start.enabled = True

    assert not start.available
    assert not start.enabled
