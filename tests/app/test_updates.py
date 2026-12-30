from collections.abc import Iterator
from importlib.metadata import version
from pathlib import Path

import pytest
from PySide6.QtGui import QAction
from pytestqt.qtbot import QtBot

from poetk.app.updates import (
    INSTALL_BLOCKED,
    SMART_APP_CONTROL_ON,
    UpdateCheck,
    UpdateMenuEntry,
    UpdatePrompt,
    Updater,
    UpdateScreen,
    UpdateState,
    find_releases,
)
from poetk.overlay import Overlay
from poetk.state import StateFile
from tests.app.conftest import FakeReleases

CHECK_ANSWERS = [
    (None, None, "up_to_date"),
    ("0.3.0", None, "found"),
    ("0.3.0", RuntimeError("GitHub is unreachable"), "check_failed"),
]
"""What GitHub has, and how a check the user asked for answers."""


@pytest.fixture
def state(tmp_path: Path) -> StateFile[UpdateState]:
    return StateFile(tmp_path / "updates.json", UpdateState)


@pytest.fixture
def updater(
    qtbot: QtBot, releases: FakeReleases, state: StateFile[UpdateState]
) -> Iterator[Updater]:
    updater = Updater(releases, state)
    yield updater
    # A thread that still uses the updater would delete it, and its timer.
    releases.finish()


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

    with qtbot.assertNotEmitted(updater.check_failed, wait=100):
        check_finds_nothing(qtbot, updater)
    releases.check_error = None
    check(qtbot, updater)

    assert "GitHub is unreachable" in caplog.text


def test_checks_now_and_then_every_hour(
    qtbot: QtBot, updater: Updater, releases: FakeReleases
) -> None:
    with qtbot.waitSignal(updater.found):
        updater.checks_regularly = True
    updater.checks_regularly = True

    assert updater.checks_regularly
    assert updater.check_interval_minutes == 60
    assert releases.checks == 1
    updater.checks_regularly = False
    assert not updater.checks_regularly


@pytest.mark.parametrize("minutes", [5, 60])
def test_a_new_interval_applies_without_checking_now(
    qtbot: QtBot, updater: Updater, releases: FakeReleases, minutes: int
) -> None:
    with qtbot.waitSignal(updater.found):
        updater.checks_regularly = True

    updater.check_interval_minutes = minutes

    assert updater.check_interval_minutes == minutes
    assert updater.checks_regularly
    assert releases.checks == 1


@pytest.mark.parametrize(("newest", "error", "answer"), CHECK_ANSWERS)
def test_checking_now_always_answers(
    qtbot: QtBot,
    updater: Updater,
    releases: FakeReleases,
    newest: str | None,
    error: Exception | None,
    answer: str,
) -> None:
    releases.newest = newest
    releases.check_error = error

    with qtbot.waitSignal(getattr(updater, answer)):
        updater.check_now()


def test_checking_now_offers_a_skipped_version(
    qtbot: QtBot, updater: Updater, prompt: UpdatePrompt
) -> None:
    check(qtbot, updater)
    screen_of(prompt).skip_button.click()

    with qtbot.waitSignal(updater.found):
        updater.check_now()


def test_checking_now_answers_for_a_check_that_runs_already(
    qtbot: QtBot, updater: Updater, releases: FakeReleases
) -> None:
    releases.newest = None
    releases.checks_answered.clear()
    updater.check()

    updater.check_now()
    assert updater.is_check_running
    with qtbot.waitSignal(updater.up_to_date):
        releases.checks_answered.set()

    assert releases.checks == 1
    assert not updater.is_check_running


def test_a_check_doesnt_disturb_a_download(
    qtbot: QtBot, updater: Updater, releases: FakeReleases
) -> None:
    check(qtbot, updater)
    releases.checks_answered.clear()
    releases.downloads_answered.clear()
    updater.check_now()
    updater.download()
    assert updater.is_downloading

    with qtbot.assertNotEmitted(updater.found):
        releases.checks_answered.set()
        qtbot.waitUntil(lambda: not updater.is_check_running)
    updater.check_now()

    assert releases.checks == 2
    with qtbot.waitSignal(updater.downloaded):
        releases.downloads_answered.set()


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
    assert releases.installed_silently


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


BLOCKED = RuntimeError(
    "Win32 error: An Application Control policy has blocked this file. (0x800711C7)"
)
"""What Velopack raises when Smart App Control doesn't let its installer start."""


def download(qtbot: QtBot, updater: Updater, prompt: UpdatePrompt) -> UpdateScreen:
    """Check for a release and download it, from the screen that offers it."""
    check(qtbot, updater)
    screen = screen_of(prompt)
    with qtbot.waitSignal(updater.downloaded):
        screen.update_button.click()
    return screen


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (BLOCKED, INSTALL_BLOCKED),
        (RuntimeError("Update.exe is missing"), "The update couldn't start: "),
    ],
    ids=["blocked by windows", "other error"],
)
def test_says_why_the_installer_didnt_start(
    qtbot: QtBot,
    updater: Updater,
    prompt: UpdatePrompt,
    releases: FakeReleases,
    error: Exception,
    message: str,
) -> None:
    screen = download(qtbot, updater, prompt)
    releases.install_error = error

    with qtbot.waitSignal(updater.install_failed):
        assert not updater.install()

    assert screen.error.text().startswith(message)
    assert not screen.error.isHidden()
    assert is_choosing(screen)


def test_started_installer_lets_poetk_quit(
    qtbot: QtBot, updater: Updater, prompt: UpdatePrompt, releases: FakeReleases
) -> None:
    download(qtbot, updater, prompt)

    assert updater.install()
    assert releases.installed == "0.3.0"


def test_warns_that_smart_app_control_may_block_the_update(
    qtbot: QtBot,
    updater: Updater,
    prompt: UpdatePrompt,
    smart_app_control_state: list[int | None],
) -> None:
    smart_app_control_state[0] = 1

    check(qtbot, updater)

    screen = screen_of(prompt)
    assert screen.warning.text() == SMART_APP_CONTROL_ON
    assert not screen.warning.isHidden()
    screen.show_download()
    assert screen.warning.isHidden()
    screen.show_failure(INSTALL_BLOCKED)
    assert screen.warning.isHidden()


def test_without_smart_app_control_there_is_no_warning(
    qtbot: QtBot, updater: Updater, prompt: UpdatePrompt
) -> None:
    check(qtbot, updater)

    assert screen_of(prompt).warning.isHidden()


@pytest.fixture
def update_check(qtbot: QtBot, updater: Updater) -> UpdateCheck:
    widget = UpdateCheck(updater)
    qtbot.addWidget(widget)
    return widget


def test_check_now_says_that_poetk_is_up_to_date(
    qtbot: QtBot, updater: Updater, releases: FakeReleases, update_check: UpdateCheck
) -> None:
    releases.newest = None
    releases.checks_answered.clear()

    update_check.button.click()
    assert update_check.status.text() == "Checking…"
    assert not update_check.button.isEnabled()
    with qtbot.waitSignal(updater.up_to_date):
        releases.checks_answered.set()

    assert update_check.status.text() == (
        f"poetk {version('poetk')} is the newest version."
    )
    assert update_check.button.isEnabled()


def test_check_now_says_what_it_found(
    qtbot: QtBot, updater: Updater, update_check: UpdateCheck
) -> None:
    with qtbot.waitSignal(updater.found):
        update_check.button.click()

    assert update_check.status.text() == "poetk 0.3.0 is available."


def test_check_now_says_why_it_failed(
    qtbot: QtBot, updater: Updater, releases: FakeReleases, update_check: UpdateCheck
) -> None:
    releases.check_error = RuntimeError("GitHub is unreachable")

    with qtbot.waitSignal(updater.check_failed):
        update_check.button.click()

    assert update_check.error.text() == "Could not check: GitHub is unreachable"
    assert not update_check.error.isHidden()
    assert update_check.status.isHidden()


@pytest.mark.parametrize(("newest", "error", "answer"), CHECK_ANSWERS)
def test_check_now_only_answers_its_own_checks(
    qtbot: QtBot,
    updater: Updater,
    releases: FakeReleases,
    update_check: UpdateCheck,
    newest: str | None,
    error: Exception | None,
    answer: str,
) -> None:
    releases.newest = newest
    releases.check_error = error

    with qtbot.waitSignal(getattr(updater, answer)):
        updater.check_now()

    assert update_check.status.text() == ""
    assert update_check.error.isHidden()


def test_a_check_now_button_that_is_gone_answers_nothing(
    qtbot: QtBot, updater: Updater
) -> None:
    # The options make the button anew each time they open.
    button = UpdateCheck(updater)
    with qtbot.waitSignal(button.destroyed):
        button.deleteLater()

    with qtbot.waitSignal(updater.found):
        updater.check_now()


@pytest.fixture
def notifications() -> list[str]:
    return []


@pytest.fixture
def entry(
    qapp: object, updater: Updater, prompt: UpdatePrompt, notifications: list[str]
) -> UpdateMenuEntry:
    return UpdateMenuEntry(QAction(), updater, prompt, notifications.append)


def test_the_menu_entry_checks_for_updates(
    qtbot: QtBot,
    updater: Updater,
    releases: FakeReleases,
    entry: UpdateMenuEntry,
    notifications: list[str],
) -> None:
    assert entry.action.isVisible()
    assert entry.action.text() == "Check for updates"
    releases.checks_answered.clear()

    entry.action.trigger()
    entry.refresh()
    assert entry.action.text() == "Checking for updates…"
    assert not entry.action.isEnabled()
    with qtbot.waitSignal(updater.found):
        releases.checks_answered.set()
    entry.refresh()

    assert entry.action.text() == "Update to poetk 0.3.0"
    assert entry.action.isEnabled()
    assert notifications == [
        "poetk 0.3.0 is available. Choose Update to poetk 0.3.0 in this menu, "
        "or switch the overlay to interactive mode."
    ]


@pytest.mark.parametrize(
    ("newest", "error", "answer", "notification"),
    [
        (None, None, "up_to_date", f"poetk {version('poetk')} is the newest version."),
        (
            "0.3.0",
            RuntimeError("GitHub is unreachable"),
            "check_failed",
            "Could not check for updates: GitHub is unreachable",
        ),
    ],
)
def test_the_menu_entry_tells_what_its_check_found(
    qtbot: QtBot,
    updater: Updater,
    releases: FakeReleases,
    entry: UpdateMenuEntry,
    notifications: list[str],
    newest: str | None,
    error: Exception | None,
    answer: str,
    notification: str,
) -> None:
    releases.newest = newest
    releases.check_error = error

    with qtbot.waitSignal(getattr(updater, answer)):
        entry.action.trigger()

    assert notifications == [notification]


def test_the_menu_entry_doesnt_tell_about_regular_checks(
    qtbot: QtBot, updater: Updater, entry: UpdateMenuEntry, notifications: list[str]
) -> None:
    check(qtbot, updater)
    entry.refresh()

    assert entry.action.text() == "Update to poetk 0.3.0"
    assert notifications == []


def test_the_menu_entry_updates_to_the_release_found(
    qtbot: QtBot,
    updater: Updater,
    releases: FakeReleases,
    prompt: UpdatePrompt,
    entry: UpdateMenuEntry,
    installs: list[None],
) -> None:
    check(qtbot, updater)
    releases.downloads_answered.clear()

    entry.action.trigger()
    entry.refresh()
    assert entry.action.text() == "Downloading poetk 0.3.0…"
    assert not entry.action.isEnabled()
    assert not is_choosing(screen_of(prompt))
    with qtbot.waitSignal(updater.downloaded):
        releases.downloads_answered.set()

    assert installs == [None]
