"""Fixtures shared by the tests of poetk and its built-in tools."""

import gc
import os
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
import shiboken6
from PySide6.QtGui import QGuiApplication, QScreen
from PySide6.QtWidgets import QApplication

from poetk import theme
from poetk.client_log import ClientLog
from poetk.config import ConfigStore
from poetk.overlay import Overlay
from poetk.overlay._window import _OverlayWindow

# Render Qt widgets without a display, e.g. in CI or WSL, on two screens. Qt
# ends the path at a colon, so it can't start with a drive like C:.
_SCREENS = Path(__file__).parent / "tests" / "screens.json"
_SCREENS_PATH = _SCREENS.relative_to(Path.cwd(), walk_up=True).as_posix()
os.environ.setdefault("QT_QPA_PLATFORM", f"offscreen:configfile={_SCREENS_PATH}")


# Python would also collect garbage in the threads that tests start, and crash
# when it deletes Qt's timers there, see `poetk.app.garbage`.
gc.disable()

_GARBAGE_LIMIT = 100_000
"""After how many new objects garbage is collected. Doing it after every test
would take longer than the tests."""


@pytest.fixture(autouse=True)
def collect_garbage() -> Iterator[None]:
    """Collect the garbage that tests leave, between them in the main thread."""
    yield
    if gc.get_count()[0] > _GARBAGE_LIMIT:
        gc.collect()


@pytest.fixture
def config_store(tmp_path: Path) -> ConfigStore:
    """A configuration store backed by a file in a temporary directory."""
    return ConfigStore(tmp_path / "config.json")


@pytest.fixture
def tool_data_root(tmp_path: Path) -> Path:
    """The folder that holds the tools' data folders. Not created yet."""
    return tmp_path / "tools"


@pytest.fixture
def client_log_path(tmp_path: Path) -> Path:
    """An empty client log file."""
    path = tmp_path / "Client.txt"
    path.touch()
    return path


@pytest.fixture
def write_log(client_log_path: Path) -> Callable[[str], None]:
    """Append a line with ``message`` to the client log, like the game does."""

    def write(message: str) -> None:
        line = f"2025/01/12 18:03:44 1234567 cff945b9 [DEBUG Client 1844] {message}\n"
        with client_log_path.open("a", encoding="utf-8") as log:
            log.write(line)

    return write


@pytest.fixture
def client_log(client_log_path: Path) -> ClientLog:
    """A client log following the file of the ``client_log_path`` fixture."""
    return ClientLog(client_log_path)


@pytest.fixture(autouse=True)
def default_theme() -> Iterator[None]:
    """Leave the default theme for the next test, as the theme is poetk's own."""
    yield
    theme._set_current(theme.DEFAULT_THEME)


@pytest.fixture(autouse=True)
def delete_overlays() -> Iterator[None]:
    """Delete the overlay windows a test leaves, with all their widgets.

    Signal connections to Python code keep overlays from being freed, so they
    would pile up, and each of their widgets would follow every change of the
    theme in later tests.
    """
    yield
    for window in QApplication.topLevelWidgets():
        if isinstance(window, _OverlayWindow):
            shiboken6.delete(window)


@pytest.fixture
def overlay(qapp: object) -> Overlay:
    """An overlay. Depends on ``qapp`` because panels hold Qt widgets."""
    return Overlay()


@pytest.fixture
def other_screen(qapp: object) -> QScreen:
    """The screen next to the primary one, see ``tests/screens.json``."""
    primary = QGuiApplication.primaryScreen()
    return next(screen for screen in QGuiApplication.screens() if screen is not primary)
