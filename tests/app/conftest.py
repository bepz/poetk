"""Sample tools and fakes for the application tests."""

import sys
import threading
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Annotated, Any

import pytest
import velopack
from pydantic import BaseModel, Field

from poetk import NoConfig, Placeholder, Tool
from poetk.app import autostart, game_focus, hotkey, smart_app_control
from poetk.hotkeys import Shortcut, parse_shortcut


@pytest.fixture(autouse=True)
def no_foreground_tracking(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the real foreground window, e.g. the terminal, out of the tests."""
    monkeypatch.setattr(game_focus, "_create_backend", lambda on_change: None)


@pytest.fixture(autouse=True)
def smart_app_control_state(monkeypatch: pytest.MonkeyPatch) -> list[int | None]:
    """Keep Windows' Smart App Control out of the tests: off, until one sets it.

    Set the first entry to 1 to turn it on.
    """
    state: list[int | None] = [0]
    monkeypatch.setattr(smart_app_control, "_read_state", lambda: state[0])
    return state


class FakeRunKey:
    """Stands in for the registry's list of programs to start on sign-in."""

    def __init__(self) -> None:
        self.command: str | None = None

    def read(self) -> str | None:
        return self.command

    def write(self, command: str) -> None:
        self.command = command

    def delete(self) -> None:
        assert self.command is not None, "Windows can't delete a missing value."
        self.command = None


@pytest.fixture(autouse=True)
def run_key(monkeypatch: pytest.MonkeyPatch) -> FakeRunKey:
    """Keep the real registry out of the tests."""
    key = FakeRunKey()
    monkeypatch.setattr(autostart, "_create_backend", lambda: key)
    return key


@pytest.fixture
def built(monkeypatch: pytest.MonkeyPatch) -> None:
    """Run the tests as if in a built poetk, not from source."""
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "executable", r"C:\Users\me\poetk\current\poetk.exe")


class FakeHotkeyBackend:
    """Stands in for Windows: shortcuts are pressed by the test."""

    def __init__(self, on_activated: Callable[[int], None]) -> None:
        self.on_activated = on_activated
        self.shortcuts: dict[int, Shortcut] = {}

    def register(self, hotkey_id: int, shortcut: Shortcut) -> bool:
        if shortcut in self.shortcuts.values():
            return False
        self.shortcuts[hotkey_id] = shortcut
        return True

    def unregister(self, hotkey_id: int) -> None:
        del self.shortcuts[hotkey_id]

    def press(self, text: str) -> None:
        for hotkey_id, shortcut in list(self.shortcuts.items()):
            if shortcut == parse_shortcut(text):
                self.on_activated(hotkey_id)


@pytest.fixture(autouse=True)
def hotkey_backends(monkeypatch: pytest.MonkeyPatch) -> list[FakeHotkeyBackend]:
    """Keep real global shortcuts out of the tests. Lists the backends made."""
    backends: list[FakeHotkeyBackend] = []

    def create_backend(on_activated: Callable[[int], None]) -> FakeHotkeyBackend:
        backends.append(FakeHotkeyBackend(on_activated))
        return backends[-1]

    monkeypatch.setattr(hotkey, "_create_backend", create_backend)
    return backends


class CounterConfig(BaseModel):
    label: str = Field(
        default="Kills", min_length=1, max_length=12, description="Shown in the panel."
    )
    step: int = Field(default=1, ge=1, le=10)
    log_folder: Annotated[Path | None, Placeholder(in_data_dir="logs")] = None


class CounterTool(Tool[CounterConfig]):
    name = "Counter"
    config_model = CounterConfig

    def start(self) -> None:
        self.context.panel.add_label(self.context.config.label)


class BrokenTool(Tool[NoConfig]):
    name = "Broken"
    config_model = NoConfig

    def start(self) -> None:
        self.context.panel.add_label("half set up")
        raise RuntimeError("broken on purpose")


class HotkeyTool(Tool):
    """Adds a hotkey that counts presses in its panel's title."""

    name = "Hotkey"

    def start(self) -> None:
        self.presses = 0
        self.context.add_hotkey("Ctrl+F1", self._count)

    def _count(self) -> None:
        self.presses += 1
        self.context.panel.title = f"Pressed {self.presses}"


class DataTool(Tool):
    """Leaves a file in its data folder when it starts."""

    name = "Data"

    def start(self) -> None:
        (self.context.data_dir / "started").touch()


@pytest.fixture
def sample_tools() -> dict[str, type[Tool[Any]]]:
    return {"counter": CounterTool}


@pytest.fixture
def counter_config() -> type[CounterConfig]:
    return CounterConfig


@pytest.fixture
def data_tool() -> type[DataTool]:
    return DataTool


@pytest.fixture
def broken_tool() -> type[BrokenTool]:
    return BrokenTool


@pytest.fixture
def hotkey_tool() -> type[HotkeyTool]:
    return HotkeyTool


def release(version: str, notes: str = "") -> velopack.UpdateInfo:
    asset = velopack.VelopackAsset(
        PackageId="poetk",
        Version=version,
        Type="Full",
        FileName=f"poetk-{version}-full.nupkg",
        SHA1="",
        SHA256="",
        Size=0,
        NotesMarkdown=notes,
        NotesHtml="",
    )
    return velopack.UpdateInfo(
        TargetFullRelease=asset, DeltasToTarget=[], IsDowngrade=False
    )


class FakeReleases:
    """Stands in for Velopack and GitHub: the test sets the newest release.

    Like GitHub, it answers in a moment. To see what poetk does while it
    waits, clear `checks_answered` or `downloads_answered`, and set it again
    to answer.
    """

    def __init__(self) -> None:
        self.checks_answered = threading.Event()
        self.checks_answered.set()
        self.downloads_answered = threading.Event()
        self.downloads_answered.set()
        self.newest: str | None = "0.3.0"
        self.notes = "## 0.3.0\n\n### Features\n\n- **Notes:** Search the notes\n"
        self.check_error: Exception | None = None
        self.download_error: Exception | None = None
        self.checks = 0
        self.installed: str | None = None
        self.installed_silently = False
        self.install_error: Exception | None = None

    def finish(self) -> None:
        """Answer everything, and wait until the threads that asked have ended."""
        self.checks_answered.set()
        self.downloads_answered.set()
        for thread in threading.enumerate():
            if thread is not threading.current_thread():
                thread.join(timeout=5)

    def check_for_updates(self) -> velopack.UpdateInfo | None:
        self.checks += 1
        self.checks_answered.wait(timeout=5)
        if self.check_error is not None:
            raise self.check_error
        return None if self.newest is None else release(self.newest, self.notes)

    def download_updates(
        self,
        update_info: velopack.UpdateInfo,
        progress_callback: Callable[[int], None] | None = None,
    ) -> None:
        self.downloads_answered.wait(timeout=5)
        if self.download_error is not None:
            raise self.download_error
        if progress_callback is not None:
            progress_callback(50)

    def wait_exit_then_apply_updates(
        self,
        update: velopack.UpdateInfo,
        silent: bool = False,
        restart: bool = True,
        restart_args: Sequence[str] | None = None,
    ) -> None:
        if self.install_error is not None:
            raise self.install_error
        self.installed = update.TargetFullRelease.Version
        self.installed_silently = silent and restart


@pytest.fixture
def releases() -> FakeReleases:
    return FakeReleases()
