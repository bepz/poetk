from datetime import date, timedelta

import pytest
from league_prices.comparison import (
    COLORS,
    DASHES,
    MAX_ITEMS,
    ComparisonChoice,
    LeagueComparison,
)
from league_prices.history import CHAOS, DIVINE, EXALTED, PriceHistory
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QListWidget, QListWidgetItem
from pytestqt.qtbot import QtBot

from poetk import PriceUnit, game_data

MIRROR = "Metadata/Items/Currency/CurrencyDuplicate"
LEAGUES = ["Oldest", "Older", "Old", "New"]


@pytest.fixture
def history() -> PriceHistory:
    """Four leagues of two days each, with prices of many items."""
    items = [DIVINE, EXALTED, CHAOS, MIRROR, *list(game_data.traded_items())[-10:]]
    history = PriceHistory()
    for number, league in enumerate(LEAGUES):
        for day in (0, 1):
            prices = dict.fromkeys(items, 0.5) | {DIVINE: 1.0, EXALTED: 0.01}
            start = date(2026, 1, 1) + timedelta(days=10 * number + day)
            history.add(start, {league: prices | {"No name": 1.0}})
    return history


def compare(
    qtbot: QtBot, history: PriceHistory, choice: ComparisonChoice | None = None
) -> LeagueComparison:
    comparison = LeagueComparison(choice or ComparisonChoice())
    qtbot.addWidget(comparison)
    comparison.show_history(history)
    return comparison


def row(comparison: LeagueComparison, view: QListWidget, name: str) -> QListWidgetItem:
    return next(row for row in comparison.rows(view) if row.text() == name)


def toggle(comparison: LeagueComparison, view: QListWidget, *names: str) -> None:
    """Click the checkboxes of ``names``, like the user does."""
    for name in names:
        clicked = row(comparison, view, name)
        checked = clicked.checkState() is Qt.CheckState.Checked
        clicked.setCheckState(
            Qt.CheckState.Unchecked if checked else Qt.CheckState.Checked
        )


def names(comparison: LeagueComparison) -> list[str]:
    return [line.name for line in comparison.chart.lines]


def test_compares_the_divine_orb_in_the_latest_leagues_at_first(
    qtbot: QtBot, history: PriceHistory
) -> None:
    comparison = compare(qtbot, history)

    assert names(comparison) == ["Older", "Old", "New"]
    assert comparison.chart.lines[0].points == [(1, 100), (2, 100)]


def test_lists_the_newest_league_first(qtbot: QtBot, history: PriceHistory) -> None:
    comparison = compare(qtbot, history)

    rows = comparison.rows(comparison.leagues)
    assert [row.text() for row in rows] == LEAGUES[::-1]


def test_shows_the_chosen_leagues_and_items(
    qtbot: QtBot, history: PriceHistory
) -> None:
    comparison = compare(qtbot, history)

    toggle(comparison, comparison.leagues, "Older", "Old", "Oldest")
    toggle(comparison, comparison.items, "Mirror of Kalandra")

    assert names(comparison) == [
        "Divine Orb, Oldest",
        "Divine Orb, New",
        "Mirror of Kalandra, Oldest",
        "Mirror of Kalandra, New",
    ]


def test_colors_tell_leagues_apart_and_dashes_items(
    qtbot: QtBot, history: PriceHistory
) -> None:
    comparison = compare(qtbot, history, ComparisonChoice(items=[DIVINE, MIRROR]))

    looks = [(line.color, line.dashes) for line in comparison.chart.lines]

    assert looks == [(color, dashes) for dashes in DASHES[:2] for color in COLORS[1:4]]


def test_with_one_league_colors_tell_items_apart(
    qtbot: QtBot, history: PriceHistory
) -> None:
    choice = ComparisonChoice(leagues=["New"], items=[DIVINE, MIRROR, CHAOS])
    comparison = compare(qtbot, history, choice)
    assert names(comparison) == ["Divine Orb", "Mirror of Kalandra", "Chaos Orb"]

    toggle(comparison, comparison.items, "Mirror of Kalandra")

    looks = [(line.color, line.dashes) for line in comparison.chart.lines]
    assert looks == [(COLORS[0], ()), (COLORS[2], ())]


def test_compares_only_so_many_items(qtbot: QtBot, history: PriceHistory) -> None:
    comparison = compare(qtbot, history)
    others = [row.text() for row in comparison.rows(comparison.items)][1:]

    toggle(comparison, comparison.items, *others[: MAX_ITEMS - 1])

    last = row(comparison, comparison.items, others[-1])
    assert comparison.items_heading.text() == f"Items ({MAX_ITEMS} of {MAX_ITEMS})"
    assert last.flags() == Qt.ItemFlag.NoItemFlags
    toggle(comparison, comparison.items, others[0])
    assert last.flags() & Qt.ItemFlag.ItemIsUserCheckable


def test_finds_items_by_name_and_lists_the_chosen_first(
    qtbot: QtBot, history: PriceHistory
) -> None:
    comparison = compare(qtbot, history, ComparisonChoice(items=[MIRROR]))

    comparison.item_filter.setText("orb EX")

    assert [row.text() for row in comparison.rows(comparison.items)] == [
        "Mirror of Kalandra",
        "Exalted Orb",
    ]


def test_shows_prices_in_the_chosen_currency(
    qtbot: QtBot, history: PriceHistory
) -> None:
    comparison = compare(qtbot, history, ComparisonChoice(items=[MIRROR]))

    comparison.unit.setCurrentIndex(comparison.unit.findData(PriceUnit.DIVINE))

    assert comparison.chart.lines[0].points == [(1, 0.5), (2, 0.5)]


def test_all_days_undoes_the_zoom(qtbot: QtBot, history: PriceHistory) -> None:
    history.add(date(2026, 3, 1), {"New": {DIVINE: 1.0, EXALTED: 0.01}})
    comparison = compare(qtbot, history)
    comparison.chart.days = (5, 10)

    comparison.all_days.click()

    assert comparison.chart.days == comparison.chart.all_days


def test_tells_what_the_user_chose(qtbot: QtBot, history: PriceHistory) -> None:
    comparison = compare(qtbot, history)
    assert comparison.choice == ComparisonChoice()

    toggle(comparison, comparison.leagues, "New")
    toggle(comparison, comparison.items, "Divine Orb", "Mirror of Kalandra")
    with qtbot.waitSignal(comparison.choice_changed):
        comparison.logarithmic.click()

    assert comparison.choice == ComparisonChoice(
        leagues=["Older", "Old"], items=[MIRROR], logarithmic=True
    )
    assert names(compare(qtbot, history, comparison.choice)) == ["Older", "Old"]


def test_forgets_items_the_game_no_longer_has(
    qtbot: QtBot, history: PriceHistory
) -> None:
    comparison = compare(qtbot, history, ComparisonChoice(items=["No name", MIRROR]))

    assert comparison.choice.items == [MIRROR]
