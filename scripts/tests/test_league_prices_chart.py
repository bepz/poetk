from typing import Any

import polars as pl
import pytest
from league_prices.chart import COLORS, DASHES, price_chart, price_table

LEAGUES = ["Old", "New", "Newest"]


def prices(leagues: list[str], items: list[str]) -> pl.DataFrame:
    """Two days of each league, on the second of which only the first item sold."""
    rows = [
        (league, item, day, 100.0 * day)
        for league in leagues
        for item in items
        for day in (1, 2)
        if day == 1 or item == items[0]
    ]
    return pl.DataFrame(rows, schema=["league", "item", "day", "price"], orient="row")


def layers(
    leagues: list[str], items: list[str], *, logarithmic: bool = False
) -> list[dict[str, Any]]:
    """What the chart tells Vega about its lines and about the day's prices."""
    chart = price_chart(
        prices(leagues, items),
        all_leagues=LEAGUES,
        items=items,
        unit="ex",
        logarithmic=logarithmic,
    )
    return chart.to_dict()["layer"]


def test_colors_tell_leagues_apart_and_dashes_items() -> None:
    lines, _day = layers(["New", "Newest"], ["Mirror", "Chaos"])

    color, dash = lines["encoding"]["color"], lines["encoding"]["strokeDash"]
    assert color["scale"] == {"domain": ["New", "Newest"], "range": list(COLORS[1:3])}
    assert dash["scale"] == {"domain": ["Mirror", "Chaos"], "range": list(DASHES[:2])}


def test_with_one_league_colors_tell_items_apart() -> None:
    lines, _day = layers(["New"], ["Mirror", "Chaos"])

    color = lines["encoding"]["color"]
    assert color["scale"] == {"domain": ["Mirror", "Chaos"], "range": list(COLORS[:2])}
    assert "strokeDash" not in lines["encoding"]


@pytest.mark.parametrize(
    ("logarithmic", "scale"), [(True, {"type": "log"}), (False, {"zero": False})]
)
def test_the_scale_can_be_logarithmic(logarithmic: bool, scale: object) -> None:
    lines, _day = layers(["New"], ["Mirror"], logarithmic=logarithmic)

    assert lines["encoding"]["y"]["scale"] == scale


def test_lists_the_prices_of_the_day_under_the_mouse() -> None:
    _lines, day = layers(["New"], ["Mirror", "Chaos"])

    titles = [tooltip["title"] for tooltip in day["encoding"]["tooltip"]]
    assert titles == ["Day", "Mirror", "Chaos"]


@pytest.mark.parametrize(
    ("leagues", "items", "columns"),
    [
        (["New"], ["Mirror"], ["New"]),
        (["Old", "New"], ["Mirror"], ["Old", "New"]),
        (["New"], ["Mirror", "Chaos"], ["Mirror", "Chaos"]),
        (["Old", "New"], ["A", "B"], ["A, Old", "B, Old", "A, New", "B, New"]),
    ],
)
def test_the_table_has_a_column_for_each_line(
    leagues: list[str], items: list[str], columns: list[str]
) -> None:
    table = price_table(prices(leagues, items))

    assert table.columns == ["day", *columns]
    assert table["day"].to_list() == [1, 2]
