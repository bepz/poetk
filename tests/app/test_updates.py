from pathlib import Path

import pytest
from PySide6.QtWidgets import QLabel
from pytestqt.qtbot import QtBot

from poetk.app.updates import (
    UpdatePrompt,
    Updater,
    UpdateState,
    find_releases,
)
from poetk.overlay import Overlay
from poetk.state import StateFile
from tests.app.conftest import FakeReleases


@pytest.fixture
def state(tmp_path: Path) -> StateFile[UpdateState]:
    return StateFile(tmp_path / "updates.json", UpdateState)


@pytest.fixture
def updater(
    qtbot: QtBot, releases: FakeReleases, state: StateFile[UpdateState]
) -> Updater:
    return Updater(releases, state)


@pytest.fixture
def installs() -> list[None]:
    """One entry for each time the prompt asked to install and restart."""
    return []


@pytest.fixture
def prompt(overlay: Overlay, updater: Updater, installs: list[None]) -> UpdatePrompt:
    return UpdatePrompt(overlay, updater, lambda: installs.append(None))


def check(qtbot: QtBot, updater: Updater) -> None:
    """Check for a release, which must be offered."""
    with qtbot.waitSignal(updater.found):
        updater.check()


def check_finds_nothing(qtbot: QtBot, updater: Updater) -> None:
    with qtbot.assertNotEmitted(updater.found, wait=100):
        updater.check()


def texts(prompt: UpdatePrompt) -> list[str]:
    assert prompt.panel is not None
    return [
        widget.text() for widget in prompt.panel.widgets if isinstance(widget, QLabel)
    ]


def test_run_from_source_there_are_no_releases_to_update_from() -> None:
    assert find_releases() is None


def test_offers_a_newer_release(
    qtbot: QtBot, updater: Updater, prompt: UpdatePrompt
) -> None:
    with qtbot.waitSignal(updater.found) as found:
        updater.check()

    assert found.args == ["0.3.0"]
    assert "poetk 0.3.0 is available." in texts(prompt)
    assert "releases/tag/v0.3.0" in texts(prompt)[1]


def test_offers_nothing_without_a_newer_release(
    qtbot: QtBot, updater: Updater, releases: FakeReleases
) -> None:
    releases.newest = None

    check_finds_nothing(qtbot, updater)


def test_a_failed_check_is_only_logged(
    qtbot: QtBot,
    updater: Updater,
    releases: FakeReleases,
    caplog: pytest.LogCaptureFixture,
) -> None:
    releases.check_error = RuntimeError("GitHub is unreachable")

    check_finds_nothing(qtbot, updater)
    releases.check_error = None
    check(qtbot, updater)

    assert "GitHub is unreachable" in caplog.text


def test_checks_now_and_regularly_while_checking(
    qtbot: QtBot, updater: Updater
) -> None:
    with qtbot.waitSignal(updater.found):
        updater.set_checking(True)
    updater.set_checking(True)

    assert updater.is_checking
    updater.set_checking(False)
    assert not updater.is_checking


def test_doesnt_offer_a_release_again_while_it_is_offered(
    qtbot: QtBot, updater: Updater, releases: FakeReleases
) -> None:
    check(qtbot, updater)

    updater.check()

    assert releases.checks == 1


def test_later_closes_the_offer_until_the_next_check(
    qtbot: QtBot, updater: Updater, prompt: UpdatePrompt, overlay: Overlay
) -> None:
    check(qtbot, updater)

    prompt.later_button.click()

    assert prompt.panel is None
    assert overlay.panels == []
    check(qtbot, updater)


def test_a_skipped_version_isnt_offered_again(
    qtbot: QtBot,
    updater: Updater,
    prompt: UpdatePrompt,
    releases: FakeReleases,
    state: StateFile[UpdateState],
) -> None:
    check(qtbot, updater)

    prompt.skip_button.click()

    assert prompt.panel is None
    check_finds_nothing(qtbot, Updater(releases, state))
    releases.newest = "0.4.0"
    check(qtbot, Updater(releases, state))


def test_skipping_without_an_offer_remembers_nothing(
    updater: Updater, state: StateFile[UpdateState]
) -> None:
    updater.skip()

    assert not state.path.exists()


def test_update_downloads_then_installs_and_restarts(
    qtbot: QtBot,
    updater: Updater,
    prompt: UpdatePrompt,
    releases: FakeReleases,
    installs: list[None],
) -> None:
    check(qtbot, updater)
    progress: list[int] = []
    updater.progress.connect(progress.append)

    with qtbot.waitSignal(updater.downloaded):
        prompt.update_button.click()
        assert not prompt.later_button.isEnabled()
    updater.install()

    assert progress == [50]
    assert "Restarting with poetk 0.3.0…" in texts(prompt)
    assert installs == [None]
    assert releases.installed == "0.3.0"


def test_shows_the_download_progress(
    qtbot: QtBot, updater: Updater, prompt: UpdatePrompt
) -> None:
    check(qtbot, updater)

    updater.progress.emit(42)

    assert "Downloading poetk 0.3.0: 42%" in texts(prompt)


def test_a_failed_download_can_be_tried_again(
    qtbot: QtBot, updater: Updater, prompt: UpdatePrompt, releases: FakeReleases
) -> None:
    check(qtbot, updater)
    releases.download_error = RuntimeError("disk full")

    with qtbot.waitSignal(updater.failed):
        prompt.update_button.click()

    assert "The download of poetk 0.3.0 failed: disk full" in texts(prompt)
    assert prompt.update_button.isEnabled()
    releases.download_error = None
    with qtbot.waitSignal(updater.downloaded):
        prompt.update_button.click()


def test_without_an_offer_nothing_downloads_or_installs(
    qtbot: QtBot, updater: Updater, releases: FakeReleases
) -> None:
    with qtbot.assertNotEmitted(updater.downloaded, wait=100):
        updater.download()
    updater.install()

    assert releases.installed is None
