from collections.abc import Iterator
from typing import override

import pytest
from poetk_craft_assist.outcome_list import OutcomeList, OutcomeRow
from poetk_craft_assist.results import Family, Group, Outcomes, Tier
from PySide6.QtCore import QCoreApplication, QEvent, QObject, Qt
from PySide6.QtWidgets import QWidget
from pytestqt.qtbot import QtBot

from poetk import game_data

TO = "\N{EN DASH}"


def mod(*lines: str) -> game_data.Mod:
    """A mod with ``lines``, which are all that the list shows of it."""
    life = game_data.mods()["IncreasedLife1"]
    (line,) = life.lines
    shown = tuple(line.model_copy(update={"text": text}) for text in lines)
    return life.model_copy(update={"lines": shown})


def family(*tiers: game_data.Mod) -> Family:
    """A mod in ``tiers``, the best first, each as likely as the others."""
    return Family(
        tuple(Tier(tier, number, 0.1) for number, tier in enumerate(tiers, 1))
    )


@pytest.fixture
def outcomes(qtbot: QtBot) -> OutcomeList:
    outcomes = OutcomeList()
    qtbot.addWidget(outcomes)
    return outcomes


def shown(outcomes: OutcomeList, *families: Family) -> list[OutcomeRow]:
    """The rows of ``families``, when a currency adds one of them."""
    outcomes.show_outcomes(Outcomes((Group("Adds one of", families),)))
    (section,) = outcomes.sections
    return list(section.rows)


class WindowSpy(QObject):
    """Notes each window that shows."""

    def __init__(self) -> None:
        super().__init__()
        self.shown: list[QWidget] = []

    @override
    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        showing = event.type() is QEvent.Type.Show
        if showing and isinstance(watched, QWidget) and watched.isWindow():
            self.shown.append(watched)
        return False


@pytest.fixture
def windows() -> Iterator[WindowSpy]:
    spy = WindowSpy()
    app = QCoreApplication.instance()
    assert app is not None
    app.installEventFilter(spy)
    yield spy
    app.removeEventFilter(spy)


def test_rows_open_no_windows(outcomes: OutcomeList, windows: WindowSpy) -> None:
    shown(outcomes, family(mod("+(10-19) to maximum Life"), mod("+5 to")))

    assert windows.shown == []


def test_mod_shows_what_all_its_tiers_can_roll(outcomes: OutcomeList) -> None:
    thorns = family(
        mod("(10-15) to (20-25) Physical Thorns damage", "+12 to Strength"),
        mod("(1-4) to (5-9) Physical Thorns damage", "+3 to Strength"),
    )

    (row,) = shown(outcomes, thorns)

    assert row.text == "(1-15) to (5-25) Physical Thorns damage\n+(3-12) to Strength"
    assert row.tier.text() == f"T1{TO}2"


@pytest.mark.parametrize(
    "worse",
    [
        mod("+(5-9) to maximum Life", "+3 to Strength"),
        mod("Life Regeneration per second"),
    ],
    ids=["more lines", "other numbers"],
)
def test_tiers_that_dont_match_show_the_best(
    outcomes: OutcomeList, worse: game_data.Mod
) -> None:
    (row,) = shown(outcomes, family(mod("+(10-19) to maximum Life"), worse))

    assert row.text == "+(10-19) to maximum Life"


def test_clicking_a_mod_shows_its_tiers(outcomes: OutcomeList, qtbot: QtBot) -> None:
    (row,) = shown(outcomes, family(mod("+(10-19) to maximum Life"), mod("+5 to")))
    outcomes.show()

    qtbot.mouseClick(row.header, Qt.MouseButton.LeftButton)
    assert row.expanded
    assert [tier.level.text() for tier in row.tier_rows] == ["Level 1", "Level 1"]

    qtbot.mouseClick(row.header, Qt.MouseButton.LeftButton)
    assert not row.expanded


def test_only_the_left_button_shows_the_tiers(
    outcomes: OutcomeList, qtbot: QtBot
) -> None:
    (row,) = shown(outcomes, family(mod("+(10-19) to maximum Life"), mod("+5 to")))
    outcomes.show()

    qtbot.mouseClick(row.header, Qt.MouseButton.RightButton)

    assert not row.expanded


def test_mod_with_one_tier_has_none_to_show(outcomes: OutcomeList) -> None:
    (row,) = shown(outcomes, family(mod("+(10-19) to maximum Life")))

    row.expanded = True

    assert not row.expandable
    assert not row.expanded
    assert row.tier.text() == "T1"
