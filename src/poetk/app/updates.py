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
from PySide6.QtGui import QIcon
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
from poetk.app.tray import ICON_PATH
from poetk.overlay import Overlay
from poetk.state import StateFile
from poetk.theme import Theme, translucent
from poetk.widgets import MarkdownView

REPOSITORY_URL = "https://github.com/bepz/poetk"

CHECK_INTERVAL_MS = 6 * 60 * 60 * 1000
"""How often poetk looks for a new release while it runs."""

UPDATES_FILE_NAME = "updates.json"
"""Stored next to the configuration file."""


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

    progress = Signal(int)
    """How much of the release is downloaded, in percent."""

    downloaded = Signal()
    """The release is downloaded and can be installed."""

    failed = Signal(str)
    """The download failed, with what went wrong."""

    _call_soon = Signal(object)

    def __init__(self, releases: Releases, state: StateFile[UpdateState]) -> None:
        """Update from ``releases``, keeping a skipped version in ``state``."""
        super().__init__()
        self._releases = releases
        self._state = state
        self._offered: velopack.UpdateInfo | None = None
        self._busy = False
        self._timer = QTimer(self)
        self._timer.setInterval(CHECK_INTERVAL_MS)
        self._timer.timeout.connect(self.check)
        self._call_soon.connect(self._call)

    @property
    def is_checking(self) -> bool:
        """Whether it checks for new releases regularly."""
        return self._timer.isActive()

    def set_checking(self, checking: bool) -> None:
        """Check for new releases now and regularly, or stop checking."""
        if checking == self.is_checking:
            return
        if checking:
            self._timer.start()
            self.check()
        else:
            self._timer.stop()

    def check(self) -> None:
        """Look for a new release, and emit `found` if there is one.

        Nothing happens while a release is offered, as it would be offered
        again. A release the user skipped isn't offered.
        """
        if self._busy or self._offered is not None:
            return
        self._busy = True
        self._in_background(
            self._releases.check_for_updates, self._checked, self._check_failed
        )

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
        if self._busy or update is None:
            return
        self._busy = True
        self._in_background(
            lambda: self._releases.download_updates(update, self._report_progress),
            lambda _: self._finish(self.downloaded.emit),
            lambda error: self._finish(lambda: self.failed.emit(str(error))),
        )

    def install(self) -> None:
        """Install the downloaded release once poetk quits, and restart it.

        Call it just before quitting poetk.
        """
        if self._offered is not None:
            self._releases.wait_exit_then_apply_updates(self._offered)

    def _checked(self, update: velopack.UpdateInfo | None) -> None:
        self._busy = False
        if update is None:
            return
        version = update.TargetFullRelease.Version
        if version == self._state.load().skipped_version:
            return
        self._offered = update
        self.found.emit(version, update.TargetFullRelease.NotesMarkdown)

    def _check_failed(self, error: Exception) -> None:
        # Offline or GitHub unreachable: not worth bothering the user.
        self._busy = False
        logger.warning("Could not check for a new poetk release: %s", error)

    def _report_progress(self, percent: int) -> None:
        self._call_soon.emit(lambda: self.progress.emit(percent))

    def _finish(self, report: Callable[[], None]) -> None:
        self._busy = False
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

    def _offer(self, version: str, notes: str) -> None:
        screen = UpdateScreen(version, notes)
        screen.update_button.clicked.connect(self._download)
        screen.later_button.clicked.connect(lambda: self._close(skip=False))
        screen.skip_button.clicked.connect(lambda: self._close(skip=True))
        self._overlay.set_cover(screen)
        self.screen = screen

    def _download(self) -> None:
        assert self.screen is not None, "Only an offer has an Update button."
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
        self.screen.show_failure(error)

    def _close(self, *, skip: bool) -> None:
        self._overlay.set_cover(None)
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

    def __init__(self, version: str, notes: str) -> None:
        """Offer poetk ``version``, with its release ``notes`` in Markdown."""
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

    def show_failure(self, error: str) -> None:
        """Offer the release again, saying why its download failed."""
        self._show_choice()
        self.hint.hide()
        self.error.setText(f"The download failed: {error}")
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
QLabel#heading {{ color: {accent}; font-size: 30px; font-weight: bold; }}
QLabel#status {{ color: {colors.dim}; font-size: 15px; }}
QLabel#caption {{ color: {colors.dim}; font-size: 11px; }}
QLabel#hint {{ color: {colors.dim}; font-size: 12px; }}
QLabel#error {{ color: {colors.error}; font-size: 13px; }}
QFrame#notes {{
    background-color: rgba(0, 0, 0, 120);
    border: 1px solid {translucent(accent, 90)};
    border-radius: 4px;
}}
QPushButton {{
    border-radius: 4px;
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
    border-radius: 5px;
}}
QProgressBar::chunk {{ background-color: {accent}; border-radius: 4px; }}
"""
