"""The chart of prices over the days of leagues."""

from collections.abc import Sequence
from typing import Any

import altair as alt
import polars as pl

from poetk import format_amount

COLORS = (
    "#338ced",
    "#e76624",
    "#00a888",
    "#d28e05",
    "#e24d8b",
    "#0aac23",
    "#9887ef",
    "#eb6263",
)
"""The colors of lines. In this order, also color-blind people can tell
neighbors apart."""

DASHES = ([1, 0], [8, 4], [2, 3], [12, 4, 2, 4], [18, 6], [8, 4, 2, 4, 2, 4])
"""How the lines of the items differ when the colors tell the leagues apart."""

MAX_ITEMS = len(DASHES)
"""How many items fit into one chart."""

HEIGHT = 560


def price_chart(
    prices: pl.DataFrame,
    *,
    all_leagues: Sequence[str],
    items: Sequence[str],
    unit: str,
    logarithmic: bool,
) -> alt.LayerChart:
    """A line for each league and item, all starting at the league's first day.

    The mouse wheel zooms the days, dragging moves them, and a double click
    shows all again. The prices always fill the height. Under the mouse, the
    chart lists the prices of the day.

    Args:
        prices: The columns ``league``, ``item``, ``day`` and ``price``.
        all_leagues: Every league there is, so that each keeps its color
            whatever ``prices`` has.
        items: The items to compare, in order.
        unit: The abbreviation of the currency of the prices.
        logarithmic: Make equal distances equal factors.
    """
    zoom = alt.selection_interval(name="zoom", bind="scales", encodings=["x"])
    # The prices of the days shown decide how far the axis goes.
    shown = "!isValid(zoom.day) || inrange(datum.day, zoom.day)"
    scale = alt.Scale(type="log") if logarithmic else alt.Scale(zero=False)
    lines = (
        alt.Chart(prices, mark=alt.MarkDef("line", strokeWidth=2, clip=True))
        .transform_filter(shown)
        .encode(
            alt.X(
                "day:Q",
                title="Day of the league",
                axis=alt.Axis(tickMinStep=1, format="d"),
                scale=alt.Scale(nice=False),
            ),
            alt.Y("price:Q", title=f"Price in {unit}", scale=scale),
            **_looks(prices, all_leagues, items),
        )
        .add_params(zoom)
    )
    return alt.LayerChart(
        layer=[lines, _day_under_mouse(prices, unit)],
        width="container",
        height=HEIGHT,
        background="transparent",
        config=alt.Config(
            axis=alt.AxisConfig(gridOpacity=0.15, labelFontSize=12, titleFontSize=12),
            legend=alt.LegendConfig(labelFontSize=12, titleFontSize=12, labelLimit=300),
        ),
    )


def _looks(
    prices: pl.DataFrame, all_leagues: Sequence[str], items: Sequence[str]
) -> dict[str, Any]:
    """Colors tell the leagues apart and dashes the items.

    With a single league, colors tell the items apart.
    """
    leagues = [name for name in all_leagues if name in set(prices["league"])]
    if len(leagues) == 1:
        colors = alt.Scale(domain=list(items), range=list(COLORS[: len(items)]))
        return {"color": alt.Color("item:N", title="Item", scale=colors)}
    by_league = {
        name: COLORS[number % len(COLORS)] for number, name in enumerate(all_leagues)
    }
    colors = alt.Scale(domain=leagues, range=[by_league[name] for name in leagues])
    dashes = alt.Scale(domain=list(items), range=list(DASHES[: len(items)]))
    return {
        "color": alt.Color("league:N", title="League", scale=colors),
        "strokeDash": alt.StrokeDash("item:N", title="Item", scale=dashes),
    }


def price_table(prices: pl.DataFrame) -> pl.DataFrame:
    """The prices with a row for each day and a column for each line.

    Columns are named by what tells the lines apart.
    """
    parts = [name for name in ("item", "league") if prices[name].n_unique() > 1]
    line = pl.concat_str(parts or ["league"], separator=", ")
    return (
        prices.with_columns(line=line)
        .pivot("line", index="day", values="price")
        .sort("day")
    )


def _day_under_mouse(prices: pl.DataFrame, unit: str) -> alt.Chart:
    """A line at the day next to the mouse, which lists its prices."""
    table = price_table(prices)
    names = table.columns[1:]
    # Vega reads dots and brackets in the names of columns as paths.
    texts = table.select(
        "day",
        *(
            pl.col(name)
            .map_elements(
                lambda price: f"{format_amount(price)} {unit}", return_dtype=pl.String
            )
            .fill_null("-")
            .alias(f"line{number}")
            for number, name in enumerate(names)
        ),
    )
    nearest = alt.selection_point(
        name="hover", on="pointermove", nearest=True, fields=["day"], empty=False
    )
    return (
        alt.Chart(texts, mark=alt.MarkDef("rule", color="#9a9a9a", clip=True))
        .encode(
            x="day:Q",
            opacity=alt.condition(nearest, alt.value(1), alt.value(0)),
            tooltip=[
                alt.Tooltip("day:Q", title="Day"),
                *(
                    alt.Tooltip(f"line{number}:N", title=name)
                    for number, name in enumerate(names)
                ),
            ],
        )
        .add_params(nearest)
    )
