from pathlib import Path

import pytest
from pytestqt.qtbot import QtBot

from poetk.file_watcher import FileWatcher

QUIET_MS = 300
"""How long a test waits to see that the handler isn't called."""


@pytest.fixture
def changes() -> list[None]:
    return []


@pytest.fixture
def watcher(qapp: object, changes: list[None]) -> FileWatcher:
    return FileWatcher(lambda: changes.append(None))


@pytest.fixture
def note(tmp_path: Path) -> Path:
    note = tmp_path / "note.md"
    note.write_text("first", encoding="utf-8")
    return note


def test_watches_nothing_at_first(watcher: FileWatcher) -> None:
    assert watcher.paths == []


def test_calls_the_handler_when_a_file_changes(
    watcher: FileWatcher, changes: list[None], note: Path, qtbot: QtBot
) -> None:
    watcher.paths = [note]

    note.write_text("second", encoding="utf-8")

    qtbot.waitUntil(lambda: len(changes) > 0)
    assert watcher.paths == [note]


def test_keeps_watching_a_replaced_file(
    watcher: FileWatcher, changes: list[None], note: Path, qtbot: QtBot
) -> None:
    watcher.paths = [note]
    replacement = note.with_name("note.md.tmp")
    replacement.write_text("second", encoding="utf-8")
    replacement.replace(note)
    qtbot.waitUntil(lambda: len(changes) > 0)
    qtbot.wait(QUIET_MS)
    changes.clear()

    note.write_text("third", encoding="utf-8")

    qtbot.waitUntil(lambda: len(changes) > 0)


def test_notices_a_file_that_appears(
    watcher: FileWatcher, changes: list[None], tmp_path: Path, qtbot: QtBot
) -> None:
    route = tmp_path / "route.toml"
    watcher.paths = [route]

    route.write_text("name = 'Act 1'", encoding="utf-8")

    qtbot.waitUntil(lambda: len(changes) > 0)


def test_watches_a_folder_but_not_its_parent(
    watcher: FileWatcher, changes: list[None], tmp_path: Path, qtbot: QtBot
) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    watcher.paths = [folder]

    (tmp_path / "elsewhere.md").write_text("", encoding="utf-8")
    qtbot.wait(QUIET_MS)
    assert changes == []

    (folder / "new.md").write_text("", encoding="utf-8")
    qtbot.waitUntil(lambda: len(changes) > 0)


def test_watches_nothing_once_the_paths_are_empty(
    watcher: FileWatcher, changes: list[None], note: Path, qtbot: QtBot
) -> None:
    watcher.paths = [note]

    watcher.paths = []
    note.write_text("second", encoding="utf-8")

    qtbot.wait(QUIET_MS)
    assert changes == []
