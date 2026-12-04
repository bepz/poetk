"""Updates poetk to its newest release on GitHub, with Velopack.

Only a poetk installed from a release can update itself: the installer and
the portable zip come with Velopack's ``Update.exe``, which replaces poetk's
files once poetk quits, and starts it again.
"""

import logging
import threading
from collections.abc import Callable, Sequence
from functools import partial
from typing import Protocol

import velopack
from pydantic import BaseModel
from PySide6.QtCore import QObject, QTimer, Signal, Slot
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QWidget

from poetk.overlay import Overlay, OverlayPanel
from poetk.state import StateFile

REPOSITORY_URL = "https://github.com/bepz/poetk"

CHECK_INTERVAL_MS = 6 * 60 * 60 * 1000
"""How often poetk looks for a new release while it runs."""

UPDATES_FILE_NAME = "updates.json"
"""Stored next to the configuration file."""

PANEL_ID = "poetk-update"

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

    found = Signal(str)
    """A newer release than the running poetk, with its version."""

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
        self.found.emit(version)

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
    """Offers a new release on the overlay, and shows how its download goes."""

    def __init__(
        self, overlay: Overlay, updater: Updater, on_downloaded: Callable[[], None]
    ) -> None:
        """Offer ``updater``'s releases on ``overlay``.

        Args:
            overlay: Where to show the offer, on a panel of its own.
            updater: Finds the releases and downloads the one the user wants.
            on_downloaded: Installs the downloaded release and quits poetk.
        """
        self._overlay = overlay
        self._updater = updater
        self._on_downloaded = on_downloaded
        self.panel: OverlayPanel | None = None
        # The panel's widgets, made anew for each offer, as closing the
        # panel deletes them.
        self.message: QLabel
        self.update_button: QPushButton
        self.later_button: QPushButton
        self.skip_button: QPushButton
        self._version = ""
        updater.found.connect(self._offer)
        updater.progress.connect(self._show_progress)
        updater.downloaded.connect(self._finish)
        updater.failed.connect(self._show_failure)

    def _offer(self, version: str) -> None:
        self._version = version
        panel = self._overlay.add_panel("Update", PANEL_ID)
        self.message = panel.add_label(f"poetk {version} is available.")
        notes = panel.add_label(
            f'<a href="{REPOSITORY_URL}/releases/tag/v{version}">What\'s new</a>'
        )
        notes.setOpenExternalLinks(True)
        self.update_button = QPushButton("Update")
        self.later_button = QPushButton("Later")
        self.skip_button = QPushButton("Skip this version")
        self.update_button.clicked.connect(self._download)
        self.later_button.clicked.connect(lambda: self._close(panel, skip=False))
        self.skip_button.clicked.connect(lambda: self._close(panel, skip=True))
        buttons = QWidget()
        row = QHBoxLayout(buttons)
        row.setContentsMargins(0, 0, 0, 0)
        for button in (self.update_button, self.later_button, self.skip_button):
            row.addWidget(button)
        panel.add_widget(buttons)
        panel.set_interactive_only(buttons)
        self.panel = panel

    def _download(self) -> None:
        self._set_buttons_enabled(False)
        self.message.setText(f"Downloading poetk {self._version}…")
        self._updater.download()

    def _show_progress(self, percent: int) -> None:
        self.message.setText(f"Downloading poetk {self._version}: {percent}%")

    def _finish(self) -> None:
        self.message.setText(f"Restarting with poetk {self._version}…")
        self._on_downloaded()

    def _show_failure(self, error: str) -> None:
        self.message.setText(f"The download of poetk {self._version} failed: {error}")
        self._set_buttons_enabled(True)

    def _close(self, panel: OverlayPanel, *, skip: bool) -> None:
        self._overlay.remove_panel(panel)
        self.panel = None
        if skip:
            self._updater.skip()
        else:
            self._updater.dismiss()

    def _set_buttons_enabled(self, enabled: bool) -> None:
        for button in (self.update_button, self.later_button, self.skip_button):
            button.setEnabled(enabled)
