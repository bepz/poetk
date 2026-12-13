import pytest
from pydantic import ValidationError
from pytestqt.qtbot import QtBot

from poetk.leagues import League, LeagueList, LeaguePicker, bundled_leagues

LEAGUES = LeagueList(
    source="test",
    leagues=[
        League(id="Rise of the Abyssal", name="Rise of the Abyssal"),
        League(id="Standard", name="Standard"),
    ],
)


def items(picker: LeaguePicker) -> list[str]:
    return [picker.itemText(index) for index in range(picker.count())]


def test_current_league_is_listed_first() -> None:
    assert LEAGUES.current.name == "Rise of the Abyssal"


def test_league_looks_up_leagues_by_id() -> None:
    league = LEAGUES.league("Standard")

    assert league is not None
    assert league.name == "Standard"
    assert LEAGUES.league("Settlers") is None


def test_a_league_list_is_never_empty() -> None:
    with pytest.raises(ValidationError):
        LeagueList(source="test", leagues=[])


def test_bundled_leagues_come_from_poe_ninja_and_include_standard() -> None:
    leagues = bundled_leagues()

    assert leagues.source == "poe.ninja"
    assert leagues.league("Standard") is not None


def test_picker_lists_leagues_by_name_in_their_order(qtbot: QtBot) -> None:
    picker = LeaguePicker(LEAGUES)
    qtbot.addWidget(picker)

    assert items(picker) == ["Rise of the Abyssal", "Standard"]
    assert picker.league == "Rise of the Abyssal"


def test_picker_chooses_league_by_id(qtbot: QtBot) -> None:
    picker = LeaguePicker(LEAGUES)
    qtbot.addWidget(picker)

    picker.league = "Standard"

    assert picker.currentText() == "Standard"
    assert picker.league == "Standard"


def test_picker_adds_unknown_league(qtbot: QtBot) -> None:
    picker = LeaguePicker(LEAGUES)
    qtbot.addWidget(picker)

    picker.league = "Settlers"

    assert picker.currentText() == "Settlers (unknown league)"
    assert picker.league == "Settlers"
    assert picker.count() == 3
