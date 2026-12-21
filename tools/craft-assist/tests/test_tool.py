import logging
from collections.abc import Callable, Iterator
from importlib.metadata import entry_points
from pathlib import Path

import pytest
from poetk_craft_assist import tool as tool_module
from poetk_craft_assist.outcome_list import LIST_HEIGHT
from poetk_craft_assist.panel import CraftView
from poetk_craft_assist.tool import (
    NO_HOTKEY_HINT,
    OWN_SHORTCUT_HINT,
    CraftAssist,
    CraftAssistConfig,
)
from pytestqt.qtbot import QtBot

from poetk import League, OverlayMode
from poetk.testing import ToolTester

AMULET = """\
Item Class: Amulets
Rarity: Normal
Distorted Amulet
--------
Item Level: 75
"""
MIRROR = "Metadata/Items/Currency/CurrencyDuplicate"
TRANSMUTATION = "Metadata/Items/Currency/CurrencyUpgradeToMagic"
REGAL_ORB = "Metadata/Items/Currency/CurrencyUpgradeMagicToRare"
MAGIC_AMULET = """\
Item Class: Amulets
Rarity: Magic
Layered Distorted Amulet
--------
Item Level: 75
--------
{ Prefix Modifier "Layered" (Tier: 6) — Armour }
16(15-20)% increased Armour
"""


class FakeReader:
    """Reads `item` right away instead of asking the game for it."""

    def __init__(self, on_read: Callable[[str | None], None]) -> None:
        self._on_read = on_read
        self.item: str | None = None
        self.reads = 0
        self.stopped = False

    def read(self) -> None:
        self.reads += 1
        self._on_read(self.item)

    def stop(self) -> None:
        self.stopped = True


@pytest.fixture
def readers(monkeypatch: pytest.MonkeyPatch) -> list[FakeReader]:
    """The readers that the tool made."""
    readers: list[FakeReader] = []

    def create(on_read: Callable[[str | None], None]) -> FakeReader:
        readers.append(FakeReader(on_read))
        return readers[-1]

    monkeypatch.setattr(tool_module, "ItemReader", create)
    return readers


@pytest.fixture
def tester(
    qapp: object, tmp_path: Path, readers: list[FakeReader]
) -> Iterator[ToolTester[CraftAssist]]:
    tester = ToolTester(CraftAssist, tmp_path, tool_id="craft-assist")
    tester.game_focused = True
    yield tester
    tester.stop()


@pytest.fixture
def tool(tester: ToolTester[CraftAssist]) -> CraftAssist:
    tester.config = CraftAssistConfig(copy_hotkey="Ctrl+D")
    return tester.start()


@pytest.fixture
def reader(tool: CraftAssist, readers: list[FakeReader]) -> FakeReader:
    """The reader of the running `tool`."""
    return readers[-1]


def test_is_registered_as_poetk_tool() -> None:
    (entry_point,) = entry_points(group="poetk.tools", name="craft-assist")

    assert entry_point.load() is CraftAssist


def test_hotkey_shows_and_logs_the_item(
    tester: ToolTester[CraftAssist],
    tool: CraftAssist,
    reader: FakeReader,
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.INFO)
    reader.item = AMULET
    assert tool.status.text() == "Press Ctrl+D to read the item under the mouse."
    assert tool.view.isHidden()

    tester.hotkeys.press("Ctrl+D")

    assert f"Copied an item:\n{AMULET}" in caplog.text
    assert tool.status.isHidden()
    assert not tool.view.isHidden()
    assert tool.panel.is_open
    assert tester.mode is OverlayMode.INTERACTIVE
    assert tool.view.item.name.text() == "Distorted Amulet"
    crafts = [button.text() for button in tool.view.crafts.buttons.values()]
    assert "Orb of Transmutation" in crafts


@pytest.fixture
def tall_view(
    tester: ToolTester[CraftAssist], tool: CraftAssist, reader: FakeReader, qtbot: QtBot
) -> CraftView:
    """The view of an amulet, on a panel that the user made much taller."""
    reader.item = AMULET
    tester.hotkeys.press("Ctrl+D")
    tester.show()
    tester.mode = OverlayMode.INTERACTIVE
    (panel,) = tester.panels
    tester.resize(panel, (600, 750))
    qtbot.waitUntil(lambda: tester.frame(panel).height() == 750)
    return tool.view


def test_labels_stay_together_on_a_resized_panel(
    tall_view: CraftView, qtbot: QtBot
) -> None:
    tall_view.crafts.buttons[MIRROR].click()

    assert tall_view.outcomes.list.isHidden()
    qtbot.waitUntil(lambda: tall_view.height() <= tall_view.sizeHint().height())


def test_list_fills_a_resized_panel(tall_view: CraftView, qtbot: QtBot) -> None:
    tall_view.crafts.buttons[TRANSMUTATION].click()

    qtbot.waitUntil(lambda: tall_view.outcomes.list.height() > LIST_HEIGHT)


def test_another_league_updates_the_shown_item(
    tester: ToolTester[CraftAssist], tool: CraftAssist, reader: FakeReader
) -> None:
    reader.item = MAGIC_AMULET
    tester.hotkeys.press("Ctrl+D")
    tool.view.crafts.buttons[REGAL_ORB].click()
    assert not tool.view.outcomes.omens.buttons

    tester.league = League(id="Standard", name="Standard")

    omens = [omen.text() for omen in tool.view.outcomes.omens.buttons.values()]
    assert "Omen of Dextral Coronation" in omens


def test_another_league_shows_nothing_without_an_item(
    tester: ToolTester[CraftAssist], tool: CraftAssist
) -> None:
    tester.league = League(id="Standard", name="Standard")

    assert tool.view.isHidden()


def test_panel_says_why_it_shows_no_item(
    tester: ToolTester[CraftAssist], tool: CraftAssist, reader: FakeReader
) -> None:
    reader.item = AMULET
    tester.hotkeys.press("Ctrl+D")

    reader.item = AMULET.replace("Normal", "Currency")
    tester.hotkeys.press("Ctrl+D")

    assert tool.status.text() == "This isn't an item to craft on."
    assert not tool.status.isHidden()
    assert tool.view.isHidden()


def test_without_an_item_the_panel_stays_closed(
    tester: ToolTester[CraftAssist], tool: CraftAssist, reader: FakeReader
) -> None:
    reader.item = MAGIC_AMULET
    tester.hotkeys.press("Ctrl+D")
    tester.mode = OverlayMode.PASSIVE

    reader.item = None
    tester.hotkeys.press("Ctrl+D")

    assert reader.reads == 2
    assert not tool.panel.is_open
    assert tester.mode is OverlayMode.PASSIVE


def test_no_keys_are_pressed_in_other_programs(
    tester: ToolTester[CraftAssist], reader: FakeReader
) -> None:
    tester.game_focused = False

    tester.hotkeys.press("Ctrl+D")

    assert reader.reads == 0


def test_stopping_the_tool_stops_reading(
    tester: ToolTester[CraftAssist], reader: FakeReader
) -> None:
    tester.stop()

    assert reader.stopped


def test_changed_hotkey_replaces_the_old_one(
    tester: ToolTester[CraftAssist], tool: CraftAssist
) -> None:
    tester.config = CraftAssistConfig(copy_hotkey="Ctrl+E")

    assert list(tester.hotkeys.handlers) == ["Ctrl+E"]


@pytest.mark.parametrize(
    ("shortcut", "status"),
    [
        (None, NO_HOTKEY_HINT),
        ("Ctrl+Alt+C", OWN_SHORTCUT_HINT),
        (
            "Ctrl+Shift+Space",
            "Open Craft assist hotkey: "
            "The shortcut 'Ctrl+Shift+Space' is already in use.",
        ),
    ],
)
def test_panel_says_why_there_is_no_hotkey(
    tester: ToolTester[CraftAssist],
    tool: CraftAssist,
    shortcut: str | None,
    status: str,
) -> None:
    tester.config = CraftAssistConfig(copy_hotkey=shortcut)

    assert tool.status.text() == status
    assert tester.hotkeys.handlers == {}


def test_copies_from_other_tools_without_a_key(
    tester: ToolTester[CraftAssist], reader: FakeReader
) -> None:
    tester.config = CraftAssistConfig()

    tester.run_action("copy_hotkey")

    assert reader.reads == 1


def test_click_next_to_the_panel_closes_it(
    tester: ToolTester[CraftAssist], tool: CraftAssist, reader: FakeReader
) -> None:
    reader.item = MAGIC_AMULET
    tester.hotkeys.press("Ctrl+D")

    tester.mode = OverlayMode.PASSIVE

    assert not tool.panel.is_open


def test_same_item_shows_as_the_player_left_it(
    tester: ToolTester[CraftAssist], tool: CraftAssist, reader: FakeReader
) -> None:
    reader.item = MAGIC_AMULET
    tester.hotkeys.press("Ctrl+D")
    tool.view.crafts.buttons[REGAL_ORB].click()
    mods = [row for section in tool.view.outcomes.list.sections for row in section.rows]
    mod = next(row for row in mods if row.expandable)
    mod.expanded = True
    tester.mode = OverlayMode.PASSIVE
    reader.item = None
    tester.hotkeys.press("Ctrl+D")

    reader.item = MAGIC_AMULET
    tester.hotkeys.press("Ctrl+D")

    assert tool.panel.is_open
    assert tool.view.outcomes.name.text() == "Regal Orb"
    assert mod.isVisibleTo(tool.view)
    assert mod.expanded


def test_changed_item_starts_without_a_pick(
    tester: ToolTester[CraftAssist], tool: CraftAssist, reader: FakeReader
) -> None:
    reader.item = MAGIC_AMULET
    tester.hotkeys.press("Ctrl+D")
    tool.view.crafts.buttons[REGAL_ORB].click()
    tester.mode = OverlayMode.PASSIVE

    reader.item = MAGIC_AMULET.replace("16(15-20)", "17(15-20)")
    tester.hotkeys.press("Ctrl+D")

    assert tool.panel.is_open
    assert tool.view.crafts.buttons[REGAL_ORB].isEnabled()
    assert tool.view.crafts.picked is None


def test_item_shows_again_after_something_else(
    tester: ToolTester[CraftAssist], tool: CraftAssist, reader: FakeReader
) -> None:
    for item in (MAGIC_AMULET, "Not an item", MAGIC_AMULET):
        reader.item = item
        tester.hotkeys.press("Ctrl+D")

    assert tool.status.isHidden()
    assert not tool.view.isHidden()


def test_same_item_replaces_the_message_about_a_new_hotkey(
    tester: ToolTester[CraftAssist], tool: CraftAssist, reader: FakeReader
) -> None:
    reader.item = MAGIC_AMULET
    tester.hotkeys.press("Ctrl+D")
    tester.config = CraftAssistConfig(copy_hotkey="Ctrl+E")
    assert not tool.status.isHidden()

    tester.hotkeys.press("Ctrl+E")

    assert tool.status.isHidden()
