import json

import pytest
from update_leagues import LEAGUES_FILE, leagues_json

from poetk.leagues import LeagueList

POE_NINJA_LEAGUES = (
    b'[{"id":"Rise of the Abyssal","name":"Rise of the Abyssal","url":"abyss"},'
    b'{"id":"Standard","name":"Standard","url":"standard"}]'
)


def test_leagues_json_lists_poe_ninjas_leagues_in_their_order() -> None:
    leagues = LeagueList.model_validate_json(leagues_json(POE_NINJA_LEAGUES))

    assert leagues.source == "poe.ninja"
    assert [league.name for league in leagues.leagues] == [
        "Rise of the Abyssal",
        "Standard",
    ]


@pytest.mark.parametrize("data", [b"[]", b'{"leagues": []}', b"<html>"])
def test_leagues_json_refuses_what_isnt_a_list_of_leagues(data: bytes) -> None:
    with pytest.raises(ValueError):
        leagues_json(data)


def test_bundled_leagues_are_written_by_the_script() -> None:
    text = LEAGUES_FILE.read_text(encoding="utf-8")
    leagues = json.loads(text)["leagues"]

    assert leagues_json(json.dumps(leagues).encode()) == text
