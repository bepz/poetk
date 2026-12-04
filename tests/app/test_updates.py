from importlib.metadata import version
from pathlib import Path

import pytest
from pytestqt.qtbot import QtBot

from poetk.app.updates import (
    UpdatePrompt,
    Updater,
    UpdateScreen,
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


def screen_of(prompt: UpdatePrompt) -> UpdateScreen:
    assert prompt.screen is not None, "A release is offered."
    return prompt.screen


def is_choosing(screen: UpdateScreen) -> bool:
    """Whether the screen offers the choice, rather than showing the download."""
    return not screen.buttons.isHidden() and screen.progress_bar.isHidden()


def test_run_from_source_there_are_no_releases_to_update_from() -> None:
    assert find_releases() is None


def test_offers_a_newer_release_over_the_whole_overlay(
    qtbot: QtBot,
    updater: Updater,
    prompt: UpdatePrompt,
    overlay: Overlay,
    releases: FakeReleases,
) -> None:
    with qtbot.waitSignal(updater.found) as found:
        updater.check()

    assert found.args == ["0.3.0", releases.notes]
    screen = screen_of(prompt)
    assert overlay.cover is screen
    assert screen.status.text() == f"Version 0.3.0 · you have {version('poetk')}"
    assert screen.notes.text().startswith("Features")
    assert "releases/tag/v0.3.0" in screen.release_link.text()
    assert is_choosing(screen)


def test_release_notes_leave_out_what_doesnt_concern_the_user(qapp: object) -> None:
    notes = """## 0.5.0 (2026-12-24)

> [!WARNING]
> This release has 1 breaking change.

### Features

- **Notes:** Search the notes

<details>
<summary>Maintenance (1)</summary>

- **Changelog:** Group the commits

</details>
"""

    screen = UpdateScreen("0.5.0", notes)

    text = screen.notes.text()
    assert text.startswith("This release has 1 breaking change.")
    assert "Search the notes" in text
    assert "Maintenance" not in text


def test_without_release_notes_links_only_the_release(qapp: object) -> None:
    screen = UpdateScreen("0.3.0", "")

    assert screen.notes_box.isHidden()
    assert not screen.release_link.isHidden()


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

    screen_of(prompt).later_button.click()

    assert prompt.screen is None
    assert overlay.cover is None
    check(qtbot, updater)


def test_a_skipped_version_isnt_offered_again(
    qtbot: QtBot,
    updater: Updater,
    prompt: UpdatePrompt,
    releases: FakeReleases,
    state: StateFile[UpdateState],
) -> None:
    check(qtbot, updater)

    screen_of(prompt).skip_button.click()

    assert prompt.screen is None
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

    screen = screen_of(prompt)

    with qtbot.waitSignal(updater.downloaded):
        screen.update_button.click()
        assert not is_choosing(screen)
        assert screen.heading.text() == "Updating to poetk 0.3.0"
    updater.install()

    assert progress == [50]
    assert screen.status.text() == "Restarting…"
    assert installs == [None]
    assert releases.installed == "0.3.0"


def test_shows_the_download_progress(
    qtbot: QtBot, updater: Updater, prompt: UpdatePrompt
) -> None:
    check(qtbot, updater)

    updater.progress.emit(42)

    assert screen_of(prompt).status.text() == "Downloading… 42%"
    assert screen_of(prompt).progress_bar.value() == 42


def test_a_failed_download_can_be_tried_again(
    qtbot: QtBot, updater: Updater, prompt: UpdatePrompt, releases: FakeReleases
) -> None:
    check(qtbot, updater)
    releases.download_error = RuntimeError("disk full")

    screen = screen_of(prompt)

    with qtbot.waitSignal(updater.failed):
        screen.update_button.click()

    assert screen.error.text() == "The download failed: disk full"
    assert not screen.error.isHidden()
    assert is_choosing(screen)
    releases.download_error = None
    with qtbot.waitSignal(updater.downloaded):
        screen.update_button.click()
    assert screen.error.isHidden()


def test_without_an_offer_nothing_downloads_or_installs(
    qtbot: QtBot, updater: Updater, releases: FakeReleases
) -> None:
    with qtbot.assertNotEmitted(updater.downloaded, wait=100):
        updater.download()
    updater.install()

    assert releases.installed is None
