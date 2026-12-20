"""What can be used on an item to change it."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum

from poetk import League, game_data
from poetk_craft_assist.desecration import is_bone
from poetk_craft_assist.reforging import is_mark


class Category(StrEnum):
    """A kind of currency, in the order to show them."""

    STANDARD = "Standard currency"
    ABYSS = "Abyssal bones"
    ESSENCES = "Essences"
    ALLOYS = "Alloys"
    MARKS = "Forgemarks and bloodmarks"
    OTHER = "Other: catalysts, emotions, fluxes and Vaal currency"


_OTHER_ACTIONS = (
    "add_alternate_quality",
    "use_liquid_emotion",
    "convert_elemental_resists_",
    "incursion_",
    "apply_incubator",
)
"""How the actions of what is in `Category.OTHER` start."""

_MOST_USED = (
    "transmute_to_magic",
    "add_mod_to_magic",
    "upgrade_magic_to_rare",
    "transmute_to_rare",
    "reroll",
    "add_mod_to_rare",
    "reroll_mod_values",
    "remove_random_mod",
    "fracture_random_mod",
    "corrupt_item",
    "transmute_to_unique",
    "duplicate",
)
"""The actions of the currency that comes first, in this order."""


@dataclass(frozen=True)
class Craft:
    """A currency or an essence that works on an item."""

    used: game_data.Currency | game_data.Essence
    omens: tuple[game_data.Omen, ...]
    """The omens that change what it does, and that work on the item too."""


type Crafts = Mapping[Category, Sequence[Craft]]
"""Everything to use on an item, apart from what goes into its sockets.

Categories without any are missing.
"""


def crafts_for(item: game_data.Item, league: League) -> Crafts:
    """What can be used on ``item`` by someone who plays in ``league``."""
    usable = frozenset(
        used_id
        for used_id in game_data.usable_on(item)
        if league.is_permanent or not game_data.is_standard_only(used_id)
    )
    crafts: dict[Category, list[Craft]] = {category: [] for category in Category}
    currency = sorted(game_data.currency().values(), key=_rank)
    for used in (*currency, *game_data.essences().values()):
        if used.id in usable:
            omens = game_data.omens_for(used.id)
            craft = Craft(used, tuple(omen for omen in omens if omen.id in usable))
            crafts[category_of(used)].append(craft)
    return {category: found for category, found in crafts.items() if found}


def category_of(used: game_data.Currency | game_data.Essence) -> Category:
    """Where to look for ``used``."""
    if isinstance(used, game_data.Essence):
        is_alloy = "VerisiumAlloy" in used.id  # They work like essences.
        return Category.ALLOYS if is_alloy else Category.ESSENCES
    if is_bone(used):
        return Category.ABYSS
    if is_mark(used):
        return Category.MARKS
    if used.action.startswith(_OTHER_ACTIONS):
        return Category.OTHER
    return Category.STANDARD


def _rank(used: game_data.Currency) -> int:
    if used.action in _MOST_USED:
        return _MOST_USED.index(used.action)
    return len(_MOST_USED)
