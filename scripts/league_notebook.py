"""Compares the prices of leagues. Open it with ``scripts/compare_leagues.py``."""

import marimo

__generated_with = "0.26.1"
app = marimo.App(width="full", app_title="League prices")


with app.setup:
    from datetime import UTC, datetime

    import marimo as mo
    import polars as pl
    from league_prices import history as prices_of
    from league_prices.chart import MAX_ITEMS, price_chart, price_table
    from league_prices.choice import UNITS, Choice, data_dir

    from poetk import StateFile, game_data


@app.cell
def _():
    downloaded = data_dir() / "history.parquet"
    with mo.status.spinner("Loading the latest prices…"):
        known = prices_of.load_latest(prices_of.HISTORY_FILE, downloaded)
        history, error = prices_of.update(known, datetime.now(UTC))
        if history.through > known.through:
            history.save(downloaded)
    status = f"Prices up to {history.through:%d %B %Y}."
    if error is not None:
        status += f" Can't load newer ones: {error}"
    return history, status


@app.cell
def _():
    choice_file = StateFile(data_dir() / "choice.json", Choice)
    saved = choice_file.load()
    return choice_file, saved


@app.cell
def _(history, saved):
    names = {
        id: item.name
        for id, item in game_data.traded_items().items()
        if id in history.items
    }
    leagues = mo.ui.multiselect(
        history.leagues[::-1],
        value=saved.known_leagues(history.leagues),
        label="Leagues",
    )
    items = mo.ui.multiselect(
        {name: id for id, name in sorted(names.items(), key=lambda item: item[1])},
        value=[names[id] for id in saved.items if id in names],
        label=f"Items (up to {MAX_ITEMS})",
        max_selections=MAX_ITEMS,
    )
    unit = mo.ui.dropdown(
        {currency.name: unit for unit, currency in UNITS.items()},
        value=UNITS[saved.unit].name,
        allow_select_none=False,
        label="Prices in",
    )
    logarithmic = mo.ui.checkbox(value=saved.logarithmic, label="Logarithmic")
    return items, leagues, logarithmic, names, unit


@app.cell
def _(choice_file, items, leagues, logarithmic, unit):
    choice = Choice(
        leagues=leagues.value,
        items=items.value,
        unit=unit.value,
        logarithmic=logarithmic.value,
    )
    choice_file.save(choice)
    return (choice,)


@app.cell
def _(choice, history, names):
    currency = UNITS[choice.unit]
    prices = history.compare(choice.leagues, choice.items, currency.id).with_columns(
        pl.col("item").replace_strict(names, return_dtype=pl.String)
    )
    return currency, prices


@app.cell
def _(
    choice, currency, history, items, leagues, logarithmic, names, prices, status, unit
):
    if prices.is_empty():
        graph = mo.md("Choose leagues and items that have prices.")
    else:
        graph = mo.vstack(
            [
                price_chart(
                    prices,
                    all_leagues=history.leagues,
                    items=[names[id] for id in choice.items],
                    unit=currency.abbreviation,
                    logarithmic=choice.logarithmic,
                ),
                mo.md("Scroll to zoom, drag to move, double-click to see all days."),
                mo.accordion({"Table": price_table(prices)}),
            ]
        )
    mo.vstack(
        [
            mo.md("# League prices"),
            mo.hstack([leagues, items, unit, logarithmic], justify="start", wrap=True),
            graph,
            mo.md(status),
        ]
    )
    return


if __name__ == "__main__":
    app.run()
