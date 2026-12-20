import pytest
from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot

from poetk.app.theme_tiles import ThemeChoice, ThemeTiles
from poetk.options import EditorContext
from poetk.theme import ThemeName


@pytest.fixture
def tiles(qtbot: QtBot) -> ThemeTiles:
    tiles = ThemeTiles(ThemeName.GOLD)
    qtbot.addWidget(tiles)
    tiles.show()
    qtbot.waitExposed(tiles)
    return tiles


def test_shows_a_tile_per_theme(tiles: ThemeTiles) -> None:
    names = [tile.text() for tile in tiles.tiles.values()]

    assert names == ["Gold", "Crimson", "Azure", "Jade", "Ash"]


def test_current_theme_is_chosen(tiles: ThemeTiles) -> None:
    assert tiles.theme_name is ThemeName.GOLD
    assert tiles.tiles[ThemeName.GOLD].isChecked()


def test_clicking_a_tile_chooses_its_theme(tiles: ThemeTiles, qtbot: QtBot) -> None:
    with qtbot.waitSignal(tiles.chosen) as chosen:
        qtbot.mouseClick(tiles.tiles[ThemeName.AZURE], Qt.MouseButton.LeftButton)

    assert chosen.args == [ThemeName.AZURE]
    assert tiles.theme_name is ThemeName.AZURE
    assert not tiles.tiles[ThemeName.GOLD].isChecked()


def test_tiles_are_drawn_chosen_focused_and_plain(
    tiles: ThemeTiles, qtbot: QtBot
) -> None:
    focused = tiles.tiles[ThemeName.ASH]
    tiles.activateWindow()
    focused.setFocus()
    qtbot.waitUntil(focused.hasFocus)

    for tile in tiles.tiles.values():
        assert not tile.grab().isNull()


def test_tiles_are_large_enough_for_their_names(tiles: ThemeTiles) -> None:
    for tile in tiles.tiles.values():
        assert tile.width() >= tile.minimumSizeHint().width()


def test_editor_reads_the_chosen_theme(qtbot: QtBot) -> None:
    editor = ThemeChoice().create(ThemeName.CRIMSON, False, EditorContext())
    qtbot.addWidget(editor.widget)

    assert editor.value() is ThemeName.CRIMSON
