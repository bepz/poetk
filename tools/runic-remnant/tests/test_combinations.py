from collections.abc import Iterator
from pathlib import Path

import pytest
from poetk_runic_remnant.combinations import (
    Combinations,
    combination_name,
    reward_price,
)
from poetk_runic_remnant.tool import RunicRemnant
from pytestqt.qtbot import QtBot

from poetk import Prices, game_data
from poetk.testing import FakeNinja, NinjaItem, ToolTester

RUNESHAPES = game_data.runeshapes()
PICTURES = game_data.runeshape_pictures()


def pictures(*runes: str) -> tuple[Path, ...]:
    return tuple(PICTURES[rune] for rune in runes)


@pytest.fixture(scope="module")
def combinations() -> Combinations:
    return Combinations(RUNESHAPES, PICTURES)


def test_finds_a_combination_by_the_pictures_of_its_runes_in_order(
    combinations: Combinations,
) -> None:
    found = combinations.find(pictures("Adaptive", "Rebirth", "Prismatic"))

    assert found == RUNESHAPES["3SlotOrbofAlchemy1"]
    assert combinations.find(pictures("Rebirth", "Adaptive", "Prismatic")) is None


def test_finds_combinations_of_runes_that_share_a_picture(
    combinations: Combinations,
) -> None:
    assert combinations.find(pictures(*["Power"] * 10)) == RUNESHAPES["10SlotBait"]


@pytest.fixture
def prices(qapp: object, tmp_path: Path, qtbot: QtBot) -> Iterator[Prices]:
    with FakeNinja() as ninja:
        ninja.set_prices(
            "Currency",
            NinjaItem("Orb of Alchemy", 0.01),
            NinjaItem("Armourer's Scrap", 0.001),
            NinjaItem("Conductive Runes", 1),
        )
        ninja.set_prices("UncutGems", NinjaItem("Uncut Spirit Gem (Level 19)", 2))
        tester = ToolTester(RunicRemnant, tmp_path, ninja=ninja)
        prices = tester.start().context.prices
        prices.update()
        qtbot.waitUntil(lambda: not prices.loading)
        yield prices
        tester.stop()


@pytest.mark.parametrize(
    ("runeshape", "divines"),
    [
        ("3SlotOrbofAlchemy1", 0.01),
        ("2SlotArmourersScrap4", 0.004),
        ("5SlotUncutSpiritGem(Level19)1", 2),
    ],
)
def test_the_reward_is_worth_its_price_times_its_count(
    prices: Prices, runeshape: str, divines: float
) -> None:
    price = reward_price(RUNESHAPES[runeshape], prices)

    assert price is not None
    assert price.divines == pytest.approx(divines)


@pytest.mark.parametrize(
    "runeshape",
    [
        "5SlotAstackofrandomcurrency1",  # No item: "5x Random Currency".
        "5SlotLevel20RuneHazard1",  # A gem of level 20, not on the exchange.
        "3SlotExaltedOrb2",  # poe.ninja has no price.
    ],
)
def test_some_rewards_have_no_price(prices: Prices, runeshape: str) -> None:
    assert reward_price(RUNESHAPES[runeshape], prices) is None


@pytest.mark.parametrize(
    ("combination", "name"),
    [
        ("3SlotOrbofAlchemy1", "1x Orb of Alchemy"),
        ("3SlotUniqueBoots1", "Unique Boots"),
        ("5SlotLevel20DetonateLiving1", "Detonate Living (level 20)"),
    ],
)
def test_names_combinations_by_what_they_make(combination: str, name: str) -> None:
    assert combination_name(RUNESHAPES[combination]) == name
