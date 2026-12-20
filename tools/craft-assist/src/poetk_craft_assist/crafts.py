"""What can be used on an item to change it."""

from collections.abc import Sequence
from dataclasses import dataclass

from poetk import League, game_data


@dataclass(frozen=True)
class Craft:
    """A currency or an essence that works on an item."""

    used: game_data.Currency | game_data.Essence
    omens: tuple[game_data.Omen, ...]
    """The omens that change what it does, and that work on the item too."""


@dataclass(frozen=True)
class Crafts:
    """Everything to use on an item, apart from what goes into its sockets."""

    currency: Sequence[Craft]
    essences: Sequence[Craft]
    """Alloys are among them, as they work the same."""


def crafts_for(item: game_data.Item, league: League) -> Crafts:
    """What can be used on ``item`` by someone who plays in ``league``."""
    usable = frozenset(
        used_id
        for used_id in game_data.usable_on(item)
        if league.is_permanent or not game_data.is_standard_only(used_id)
    )

    def craft(used: game_data.Currency | game_data.Essence) -> Craft:
        omens = game_data.omens_for(used.id)
        return Craft(used, tuple(omen for omen in omens if omen.id in usable))

    return Crafts(
        currency=[
            craft(used) for used in game_data.currency().values() if used.id in usable
        ],
        essences=[
            craft(used) for used in game_data.essences().values() if used.id in usable
        ],
    )
