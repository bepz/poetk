"""Fixtures shared by the tests of poetk and its built-in tools."""

import os
from collections.abc import Callable
from pathlib import Path

import pytest

from poetk.client_log import ClientLog
from poetk.config import ConfigStore
from poetk.overlay import Overlay

# Render Qt widgets without a display, e.g. in CI or WSL.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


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


@pytest.fixture
def overlay(qapp: object) -> Overlay:
    """An overlay. Depends on ``qapp`` because panels hold Qt widgets."""
    return Overlay()
