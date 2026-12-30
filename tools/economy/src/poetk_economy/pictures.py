"""The pictures of items that poetk ships, which needn't be downloaded."""

from functools import cache
from pathlib import Path

from poetk import Price, game_data


def shipped_picture(price: Price) -> Path | None:
    """The picture that poetk ships of a unique item or a tablet, if it has one."""
    if price.listings is None:
        return None
    tablet = _tablets().get(price.item_name)
    if tablet is not None:
        return game_data.picture(tablet)
    return game_data.unique_picture(price.item_name)


@cache
def _tablets() -> dict[str, str]:
    """The ids of the tablets by their name."""
    return {
        base.name: base.id
        for base in game_data.base_items().values()
        if base.domain == "tablet"
    }
