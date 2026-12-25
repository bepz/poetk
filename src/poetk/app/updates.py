"""Updates poetk to its newest release on GitHub, with Velopack.

Only a poetk installed from a release can update itself: the installer and
the portable zip come with Velopack's ``Update.exe``, which replaces poetk's
files once poetk quits, and starts it again.
"""

import logging
import re
import threading
from collections.abc import Callable, Sequence
from functools import partial
from importlib.metadata import version as installed_version
from typing import Protocol

import velopack
from pydantic import BaseModel
from PySide6.QtCore import QObject, QSize, Qt, QTimer, Signal, Slot
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from poetk import theme
from poetk.app import smart_app_control
from poetk.app.tray import ICON_PATH
from poetk.overlay import Overlay
from poetk.state import StateFile
from poetk.theme import Theme, translucent
from poetk.widgets import MarkdownView

REPOSITORY_URL = "https://github.com/bepz/poetk"

UPDATES_FILE_NAME = "updates.json"
"""Stored next to the configuration file."""

CANT_UPDATE = "Only poetk installed from a release updates itself."
"""Shown in the options of poetk run from source or an unpacked build."""

_TURN_OFF = (
    "turn Smart App Control off in Windows Security, under App & browser control"
)

SMART_APP_CONTROL_ON = (
    "Smart App Control is on in Windows. poetk isn't signed, so it may block "
    f"the update, and poetk then doesn't start again until you {_TURN_OFF}."
)
"""Shown with a new release while Smart App Control could block it."""

INSTALL_BLOCKED = (
    "Windows didn't let the update start, probably because of Smart App "
    f"Control, as poetk isn't signed. To update, {_TURN_OFF}, and try again."
)
"""Shown when Windows doesn't let Velopack's installer start."""

_MINUTE_MS = 60 * 1000


logger = logging.getLogger(__name__)


class Releases(Protocol):
    """What poetk uses of Velopack's ``UpdateManager``."""

    def check_for_updates(self) -> velopack.UpdateInfo | None:
        """The newest release, if it is newer than the running poetk."""
        ...

    def download_updates(
        self,
        update_info: velopack.UpdateInfo,
        progress_callback: Callable[[int], None] | None = None,
    ) -> None:
        """Download the release, telling ``progress_callback`` the percentage."""
        ...

    def wait_exit_then_apply_updates(
        self,
        update: velopack.UpdateInfo,
        silent: bool = False,
        restart: bool = True,
        restart_args: Sequence[str] | None = None,
    ) -> None:
        """Install the downloaded release once poetk quits, then restart it."""
        ...


def find_releases() -> Releases | None:
    """The releases to update from, or `None` if poetk wasn't installed from one."""
    try:
        return velopack.UpdateManager(velopack.GithubSource(REPOSITORY_URL))
    except RuntimeError:
        # Velopack can't update poetk run from source, or an unpacked build.
        return None


class UpdateState(BaseModel):
    """What poetk remembers about updates between sessions."""

    skipped_version: str | None = None


class Updater(QObject):
    """Checks for, downloads and installs new releases in the background.

    Velopack blocks while it talks to GitHub, so it runs in a thread of its
    own. The signals still come in Qt's main thread.
    """

    found = Signal(str, str)
    """A newer release than the running poetk: its version, and its release
    notes in Markdown, which are empty for releases before 0.5.0."""

    up_to_date = Signal()
    """`check_now` found no newer release."""

    check_failed = Signal(str)
    """`check_now` couldn't look for releases, with what went wrong."""

    progress = Signal(int)
    """How much of the release is downloaded, in percent."""

    downloaded = Signal()
    """The release is downloaded and can be installed."""

    failed = Signal(str)
    """The download failed, with what went wrong."""

    install_failed = Signal(str)
    """`install` couldn't start the installer, with what to tell the user."""

    _call_soon = Signal(object)

    def __init__(self, releases: Releases, state: StateFile[UpdateState]) -> None:
        """Update from ``releases``, keeping a skipped version in ``state``."""
        super().__init__()
        self._releases = releases
        self._state = state
        self._offered: velopack.UpdateInfo | None = None
        self._checking = False
        self._asked = False
        """Whether the running check reports to the user, see `check_now`."""
        self._downloading = False
        self._timer = QTimer(self)
        self._timer.setInterval(60 * _MINUTE_MS)
        self._timer.timeout.connect(self.check)
        self._call_soon.connect(self._call)

    @property
    def checks_regularly(self) -> bool:
        """Whether it checks every `check_interval_minutes`.

        When it starts checking, it checks right away.
        """
        return self._timer.isActive()

    @checks_regularly.setter
    def checks_regularly(self, checks: bool) -> None:
        if checks == self.checks_regularly:
            return
        if not checks:
            self._timer.stop()
            return
        self._timer.start()
        self.check()

    @property
    def check_interval_minutes(self) -> int:
        """How long it waits between two regular checks, at first an hour.

        A new interval applies without checking right away.
        """
        return self._timer.interval() // _MINUTE_MS

    @check_interval_minutes.setter
    def check_interval_minutes(self, minutes: int) -> None:
        # Qt restarts a running timer even with the interval it has.
        if minutes != self.check_interval_minutes:
            self._timer.setInterval(minutes * _MINUTE_MS)

    @property
    def is_check_running(self) -> bool:
        """Whether it looks for a new release right now."""
        return self._checking

    @property
    def is_downloading(self) -> bool:
        """Whether it downloads the offered release right now."""
        return self._downloading

    @property
    def offered_version(self) -> str | None:
        """The version of the release it offers, if it found one."""
        if self._offered is None:
            return None
        return self._offered.TargetFullRelease.Version

    def check(self) -> None:
        """Look for a new release, and emit `found` if there is one.

        Nothing happens while a release is offered, as it would be offered
        again. A release the user skipped isn't offered.
        """
        if self._offered is None:
            self._start_check(asked=False)

    def check_now(self) -> None:
        """Look for a new release because the user asked to, and say what it found.

        Unlike `check`, it emits `up_to_date` or `check_failed` if it finds
        none, offers a release the user skipped, and offers the offered
        release again. Nothing happens while a release downloads.
        """
        self._start_check(asked=True)

    def dismiss(self) -> None:
        """Don't install the offered release now; offer it again later."""
        self._offered = None

    def skip(self) -> None:
        """Never offer the offered release again, only newer ones."""
        if self._offered is not None:
            version = self._offered.TargetFullRelease.Version
            self._state.save(UpdateState(skipped_version=version))
        self._offered = None

    def download(self) -> None:
        """Download the offered release, then emit `downloaded` or `failed`."""
        update = self._offered
        if self._downloading or update is None:
            return
        self._downloading = True
        self._in_background(
            lambda: self._releases.download_updates(update, self._report_progress),
            lambda _: self._finish(self.downloaded.emit),
            lambda error: self._finish(lambda: self.failed.emit(str(error))),
        )

    def install(self) -> bool:
        """Install the downloaded release once poetk quits, and restart it.

        Call it just before quitting poetk. The installer shows no window:
        the update screen already said that poetk restarts.

        Returns:
            Whether the installer started, so that poetk can quit. If it
            didn't, `install_failed` says why.
        """
        if self._offered is None:
            return False
        try:
            self._releases.wait_exit_then_apply_updates(self._offered, silent=True)
        # Velopack raises plain exceptions.
        except Exception as error:
            logger.warning("Could not start the installer: %s", error)
            if smart_app_control.blocked_start(error):
                self.install_failed.emit(INSTALL_BLOCKED)
            else:
                self.install_failed.emit(f"The update couldn't start: {error}")
            return False
        return True

    def _start_check(self, *, asked: bool) -> None:
        if self._downloading:
            return
        # A check that runs already reports to the user too, if they ask.
        self._asked = self._asked or asked
        if self._checking:
            return
        self._checking = True
        self._in_background(
            self._releases.check_for_updates, self._checked, self._check_failed
        )

    def _checked(self, update: velopack.UpdateInfo | None) -> None:
        asked = self._end_check()
        if self._downloading:
            return  # The user chose to update while it checked.
        if update is None:
            if asked:
                self.up_to_date.emit()
            return
        version = update.TargetFullRelease.Version
        if not asked and version == self._state.load().skipped_version:
            return
        self._offered = update
        self.found.emit(version, update.TargetFullRelease.NotesMarkdown)

    def _check_failed(self, error: Exception) -> None:
        logger.warning("Could not check for a new poetk release: %s", error)
        # Offline or GitHub unreachable: only worth telling a user who asked.
        if self._end_check():
            self.check_failed.emit(str(error))

    def _end_check(self) -> bool:
        """Note that the check is over, and whether the user asked for it."""
        asked = self._asked
        self._checking = False
        self._asked = False
        return asked

    def _report_progress(self, percent: int) -> None:
        self._call_soon.emit(lambda: self.progress.emit(percent))

    def _finish(self, report: Callable[[], None]) -> None:
        self._downloading = False
        report()

    def _in_background[T](
        self,
        work: Callable[[], T],
        done: Callable[[T], None],
        failed: Callable[[Exception], None],
    ) -> None:
        """Run ``work`` in a thread, then ``done`` or ``failed`` in this one."""

        def run() -> None:
            try:
                result = work()
            # Velopack raises plain exceptions, e.g. when GitHub is unreachable.
            except Exception as error:
                self._call_soon.emit(partial(failed, error))
            else:
                self._call_soon.emit(partial(done, result))

        threading.Thread(target=run, daemon=True).start()

    @Slot(object)
    def _call(self, function: Callable[[], None]) -> None:
        # Connected to a signal of this object, which lives in the main
        # thread, so a signal emitted in another thread gets here queued.
        function()


class UpdatePrompt:
    """Offers a new release over the whole overlay, and shows how it downloads.

    The offer covers the overlay each time it becomes interactive, until the
    user chooses to update, to wait, or to skip the release.
    """

    def __init__(
        self, overlay: Overlay, updater: Updater, on_downloaded: Callable[[], None]
    ) -> None:
        """Offer ``updater``'s releases on ``overlay``.

        Args:
            overlay: Where to show the offer, as its cover.
            updater: Finds the releases and downloads the one the user wants.
            on_downloaded: Installs the downloaded release and quits poetk.
        """
        self._overlay = overlay
        self._updater = updater
        self._on_downloaded = on_downloaded
        self.screen: UpdateScreen | None = None
        updater.found.connect(self._offer)
        updater.progress.connect(self._show_progress)
        updater.downloaded.connect(self._finish)
        updater.failed.connect(self._show_failure)
        updater.install_failed.connect(self._show_install_failure)

    def _offer(self, version: str, notes: str) -> None:
        warning = SMART_APP_CONTROL_ON if smart_app_control.is_on() else ""
        screen = UpdateScreen(version, notes, warning=warning)
        screen.update_button.clicked.connect(self.download)
        screen.later_button.clicked.connect(lambda: self._close(skip=False))
        screen.skip_button.clicked.connect(lambda: self._close(skip=True))
        self._overlay.cover = screen
        self.screen = screen

    def download(self) -> None:
        """Download the offered release, and show how it goes."""
        assert self.screen is not None, "Only an offered release downloads."
        self.screen.show_download()
        self._updater.download()

    def _show_progress(self, percent: int) -> None:
        assert self.screen is not None, "Only an offered release downloads."
        self.screen.show_progress(percent)

    def _finish(self) -> None:
        assert self.screen is not None, "Only an offered release downloads."
        self.screen.show_restarting()
        self._on_downloaded()

    def _show_failure(self, error: str) -> None:
        assert self.screen is not None, "Only an offered release downloads."
        self.screen.show_failure(f"The download failed: {error}")

    def _show_install_failure(self, message: str) -> None:
        assert self.screen is not None, "Only an offered release installs."
        self.screen.show_failure(message)

    def _close(self, *, skip: bool) -> None:
        self._overlay.cover = None
        self.screen = None
        if skip:
            self._updater.skip()
        else:
            self._updater.dismiss()


_SCREEN_WIDTH = 560
"""How wide the content of the update screen is, in pixels."""

_NOTES_MAX_HEIGHT = 260
"""Longer release notes scroll."""

_APP_ICON_SIZE = QSize(96, 96)


class UpdateScreen(QFrame):
    """A new release over the whole overlay: what's new, and whether to update.

    After the user chose to update, it shows how the download goes instead.
    """

    def __init__(self, version: str, notes: str, *, warning: str = "") -> None:
        """Offer poetk ``version``, with its release ``notes`` in Markdown.

        A ``warning`` shows below the notes, like that Smart App Control may
        block the update.
        """
        super().__init__()
        self.setObjectName("updateScreen")
        theme.style(self, _screen_style)
        self._version = version

        icon = QLabel()
        icon.setPixmap(QIcon(str(ICON_PATH)).pixmap(_APP_ICON_SIZE))
        self.heading = QLabel()
        self.heading.setObjectName("heading")
        self.status = QLabel()
        self.status.setObjectName("status")

        self.notes = MarkdownView(_SCREEN_WIDTH, _NOTES_MAX_HEIGHT)
        self.notes.show_markdown(_readable(notes))
        self.notes_box = QFrame()
        self.notes_box.setObjectName("notes")
        notes_layout = QVBoxLayout(self.notes_box)
        notes_layout.setContentsMargins(16, 12, 16, 12)
        caption = QLabel("WHAT'S NEW")
        caption.setObjectName("caption")
        notes_layout.addWidget(caption)
        notes_layout.addWidget(self.notes)

        self.release_link = QLabel()
        self.release_link.setOpenExternalLinks(True)
        theme.follow(self.release_link, self._link_release)

        self.warning = QLabel(warning)
        self.warning.setObjectName("warning")
        self.warning.setWordWrap(True)
        self.warning.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        self.update_button = QPushButton("Update and restart")
        self.update_button.setObjectName("update")
        self.later_button = QPushButton("Later")
        self.later_button.setObjectName("later")
        self.skip_button = QPushButton("Skip this version")
        self.skip_button.setObjectName("skip")
        self.buttons = QWidget()
        row = QHBoxLayout(self.buttons)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(12)
        row.addStretch()
        for button in (self.update_button, self.later_button, self.skip_button):
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            row.addWidget(button)
        row.addStretch()

        self.hint = QLabel("Takes a few seconds. Your options, layout and data stay.")
        self.hint.setObjectName("hint")
        self.error = QLabel()
        self.error.setObjectName("error")
        self.error.setWordWrap(True)
        self.error.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.progress_bar = QProgressBar()
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedHeight(10)

        column = QWidget()
        column.setFixedWidth(_SCREEN_WIDTH)
        layout = QVBoxLayout(column)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        center = Qt.AlignmentFlag.AlignHCenter
        layout.addWidget(icon, alignment=center)
        layout.addSpacing(6)
        layout.addWidget(self.heading, alignment=center)
        layout.addWidget(self.status, alignment=center)
        layout.addSpacing(10)
        layout.addWidget(self.notes_box)
        layout.addWidget(self.release_link, alignment=center)
        layout.addWidget(self.warning)
        layout.addWidget(self.progress_bar)
        layout.addSpacing(12)
        layout.addWidget(self.buttons)
        layout.addWidget(self.hint, alignment=center)
        layout.addWidget(self.error)
        outer = QVBoxLayout(self)
        outer.addWidget(column, alignment=Qt.AlignmentFlag.AlignCenter)

        self._show_choice()

    def show_download(self) -> None:
        """Show that the release downloads, instead of the choice."""
        self.heading.setText(f"Updating to poetk {self._version}")
        self._set_choosing(False)
        self.show_progress(0)

    def show_progress(self, percent: int) -> None:
        """Show that ``percent`` of the release is downloaded."""
        self.status.setText(f"Downloading… {percent}%")
        self.progress_bar.setValue(percent)

    def show_restarting(self) -> None:
        """Show that poetk restarts to install the release."""
        self.status.setText("Restarting…")
        self.progress_bar.setValue(100)

    def show_failure(self, message: str) -> None:
        """Offer the release again, with a ``message`` on what went wrong."""
        self._show_choice()
        # The message says all, also what a warning said would happen.
        self.hint.hide()
        self.warning.hide()
        self.error.setText(message)
        self.error.show()

    def _show_choice(self) -> None:
        self.heading.setText("A new poetk is ready")
        self.status.setText(
            f"Version {self._version} · you have {installed_version('poetk')}"
        )
        self._set_choosing(True)

    def _set_choosing(self, choosing: bool) -> None:
        self.notes_box.setVisible(choosing and bool(self.notes.text()))
        for widget in (self.release_link, self.buttons, self.hint):
            widget.setVisible(choosing)
        self.warning.setVisible(choosing and bool(self.warning.text()))
        self.error.hide()
        self.progress_bar.setVisible(not choosing)

    def _link_release(self, colors: Theme) -> None:
        url = f"{REPOSITORY_URL}/releases/tag/v{self._version}"
        self.release_link.setText(
            f'<a href="{url}" style="color: {colors.dim};">The release on GitHub</a>'
        )


def _readable(notes: str) -> str:
    """The release ``notes`` from the changelog, without what the screen has.

    That is the version, which the screen shows already, the maintenance,
    which doesn't change poetk, and GitHub's syntax for a warning.
    """
    notes = re.sub(r"\A\s*## .*\n", "", notes)
    notes = re.sub(r"<details>.*?</details>", "", notes, flags=re.DOTALL)
    return re.sub(r"^> \[!WARNING\]\n> ", "", notes, flags=re.MULTILINE).strip()


def _screen_style(colors: Theme) -> str:
    accent = colors.accent
    return f"""
QFrame#updateScreen {{ background-color: {translucent(colors.background, 220)}; }}
QLabel {{ color: {colors.text}; }}
QLabel#heading {{
    color: {accent};
    font-size: 30px;
    font-weight: bold;
}}
QLabel#status {{ color: {colors.dim}; font-size: 15px; }}
QLabel#caption {{ color: {colors.dim}; font-size: 11px; }}
QLabel#hint {{ color: {colors.dim}; font-size: 12px; }}
QLabel#error {{ color: {colors.error}; font-size: 13px; }}
QLabel#warning {{ color: {colors.error}; font-size: 13px; }}
QFrame#notes {{
    background-color: rgba(0, 0, 0, 120);
    border: 1px solid {translucent(accent, 90)};
    border-radius: 2px;
}}
QPushButton {{
    border-radius: 2px;
    padding: 8px 22px;
    font-size: 15px;
}}
QPushButton#update {{
    background-color: {accent};
    color: {colors.background};
    border: 1px solid {accent};
    font-weight: bold;
}}
QPushButton#update:hover {{ background-color: {translucent(accent, 210)}; }}
QPushButton#later {{
    background-color: {translucent(accent, 40)};
    color: {accent};
    border: 1px solid {translucent(accent, 160)};
}}
QPushButton#later:hover {{ background-color: {translucent(accent, 80)}; }}
QPushButton#skip {{
    background: transparent;
    border: none;
    color: {colors.dim};
    font-size: 13px;
    text-decoration: underline;
    padding: 8px 6px;
}}
QPushButton#skip:hover {{ color: {colors.text}; }}
QProgressBar {{
    background-color: rgba(0, 0, 0, 160);
    border: 1px solid {translucent(accent, 100)};
    border-radius: 2px;
}}
QProgressBar::chunk {{ background-color: {accent}; border-radius: 1px; }}
"""


class UpdateCheck(QWidget):
    """A button that checks for a new release right away, and what it found.

    For the options: a release it finds is offered over the whole overlay,
    like one found by the regular checks.
    """

    def __init__(self, updater: Updater | None) -> None:
        """Check with ``updater``, or gray out the button without one.

        Without an updater, poetk can't update itself, see `find_releases`.
        """
        super().__init__()
        self._asked = False
        self.button = QPushButton("Check now")
        self.button.setToolTip("Look for a new poetk release on GitHub right away.")
        self.status = QLabel()
        self.error = QLabel()
        self.error.setWordWrap(True)
        self.error.hide()
        theme.style(self.error, lambda colors: f"color: {colors.error};")
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.button)
        row.addWidget(self.status)
        row.addWidget(self.error, stretch=1)
        row.addStretch()
        if updater is None:
            self.button.setEnabled(False)
            self._show(CANT_UPDATE)
            return
        self.button.clicked.connect(lambda: self._check(updater))
        updater.found.connect(self._found)
        updater.up_to_date.connect(self._up_to_date)
        updater.check_failed.connect(self._failed)

    def _check(self, updater: Updater) -> None:
        self._asked = True
        self.button.setEnabled(False)
        self._show("Checking…")
        updater.check_now()

    @Slot(str, str)
    def _found(self, version: str, notes: str) -> None:
        if self._end_check():
            self._show(f"poetk {version} is available.")

    @Slot()
    def _up_to_date(self) -> None:
        if self._end_check():
            self._show(f"poetk {installed_version('poetk')} is the newest version.")

    @Slot(str)
    def _failed(self, error: str) -> None:
        if self._end_check():
            self.status.hide()
            self.error.setText(f"Could not check: {error}")
            self.error.show()

    def _end_check(self) -> bool:
        """Note that the check is over, and whether it was this button's."""
        asked = self._asked
        self._asked = False
        self.button.setEnabled(True)
        return asked

    def _show(self, text: str) -> None:
        self.status.setText(text)
        self.status.show()
        self.error.hide()


class UpdateMenuEntry:
    """An entry in the tray icon's menu that checks for a new release, or updates.

    Its text says what it does when the menu opens: check for updates,
    update to the release found, or nothing while it checks or downloads.
    """

    def __init__(
        self,
        action: QAction,
        updater: Updater,
        prompt: UpdatePrompt,
        notify: Callable[[str], None],
    ) -> None:
        """Make ``action`` the entry.

        Args:
            action: The entry in the menu.
            updater: Finds the releases.
            prompt: Downloads the release found, showing how it goes.
            notify: Tells the user what a check from the menu found.
        """
        self.action = action
        self._updater = updater
        self._prompt = prompt
        self._notify = notify
        self._asked = False
        action.triggered.connect(self._choose)
        updater.found.connect(self._found)
        updater.up_to_date.connect(self._up_to_date)
        updater.check_failed.connect(self._failed)
        self.refresh()

    def refresh(self) -> None:
        """Say what the entry does now. Call it when the menu opens."""
        version = self._updater.offered_version
        if self._updater.is_downloading:
            text = f"Downloading poetk {version}…"
        elif self._updater.is_check_running:
            text = "Checking for updates…"
        elif version is not None:
            text = f"Update to poetk {version}"
        else:
            text = "Check for updates"
        self.action.setText(text)
        self.action.setEnabled(
            not self._updater.is_downloading and not self._updater.is_check_running
        )

    def _choose(self) -> None:
        if self._updater.offered_version is not None:
            self._prompt.download()
        else:
            self._asked = True
            self._updater.check_now()

    def _found(self, version: str, notes: str) -> None:
        self._answer(
            f"poetk {version} is available. Choose Update to poetk {version} "
            "in this menu, or switch the overlay to interactive mode."
        )

    def _up_to_date(self) -> None:
        self._answer(f"poetk {installed_version('poetk')} is the newest version.")

    def _failed(self, error: str) -> None:
        self._answer(f"Could not check for updates: {error}")

    def _answer(self, message: str) -> None:
        """Tell the user what the check found, if they asked from the menu."""
        if self._asked:
            self._asked = False
            self._notify(message)
