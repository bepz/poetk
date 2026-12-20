from collections.abc import Iterator

import pytest
from poetk_craft_assist import reader as reader_module
from poetk_craft_assist.reader import COPY_SHORTCUT, TIMEOUT_MS, ItemReader
from PySide6.QtGui import QClipboard, QGuiApplication
from pytestqt.qtbot import QtBot

BEFORE = "what the player copied"


class FakeGame:
    """Copies `copies` to the clipboard, one after another, when asked to."""

    def __init__(self) -> None:
        self.copies: list[str] = []
        self.pressed: list[str] = []

    def hold_keys(self, combination: str, duration_ms: int) -> None:
        assert duration_ms > 0
        self.pressed.append(combination)
        for text in self.copies:
            QGuiApplication.clipboard().setText(text)


@pytest.fixture
def game(monkeypatch: pytest.MonkeyPatch) -> FakeGame:
    game = FakeGame()
    monkeypatch.setattr(reader_module, "hold_keys", game.hold_keys)
    return game


@pytest.fixture
def clipboard(qapp: object) -> QClipboard:
    clipboard = QGuiApplication.clipboard()
    clipboard.setText(BEFORE)
    return clipboard


@pytest.fixture
def items(game: FakeGame, clipboard: QClipboard) -> list[str | None]:
    """What `reader` reads."""
    return []


@pytest.fixture
def reader(items: list[str | None]) -> Iterator[ItemReader]:
    reader = ItemReader(items.append)
    yield reader
    reader.stop()


def test_reads_the_item_and_restores_the_clipboard(
    reader: ItemReader,
    items: list[str | None],
    game: FakeGame,
    clipboard: QClipboard,
    qtbot: QtBot,
) -> None:
    game.copies = ["Item Class: Rings\r\nRarity: Rare\r\n"]

    reader.read()

    qtbot.waitUntil(lambda: items == ["Item Class: Rings\nRarity: Rare\n"])
    qtbot.waitUntil(lambda: clipboard.text() == BEFORE)
    assert game.pressed == [COPY_SHORTCUT]


def test_an_emptied_clipboard_isnt_the_item_yet(
    reader: ItemReader, items: list[str | None], game: FakeGame, qtbot: QtBot
) -> None:
    game.copies = ["", "Item Class: Rings"]

    reader.read()

    qtbot.waitUntil(lambda: items == ["Item Class: Rings"])


def test_without_an_item_it_gives_up(
    reader: ItemReader,
    items: list[str | None],
    clipboard: QClipboard,
    qtbot: QtBot,
) -> None:
    reader.read()

    qtbot.waitUntil(lambda: items == [None], timeout=TIMEOUT_MS * 10)
    clipboard.setText("copied by the player afterwards")
    assert items == [None]


def test_a_second_press_waits_for_the_first_item(
    reader: ItemReader, game: FakeGame
) -> None:
    reader.read()
    reader.read()

    assert game.pressed == [COPY_SHORTCUT]


def test_a_stopped_reader_ignores_the_clipboard(
    reader: ItemReader, items: list[str | None], clipboard: QClipboard
) -> None:
    reader.read()
    reader.stop()

    clipboard.setText("copied by the player afterwards")

    assert items == []
