"""The game's data: items, mods, currency, and what can be used on what.

Import the module and ask it for what you need::

    from poetk import game_data

    ring = game_data.base_items()["Metadata/Items/Rings/FourRing1"]
    item = game_data.Item(base=ring, level=80, rarity=game_data.Rarity.MAGIC)
    for used_id in game_data.usable_on(item):
        ...

Nearly everything is found by the game's id, as names aren't unique. The same
ids are used everywhere: `picture` has the picture for the id of a currency, and
`Translation.items` its name in another language. Unique items have no id:
`unique_picture` finds theirs by name.

poetk's developers update the data with ``scripts/update_game_data.py`` after a
patch of the game, so it can be older than the game: `version` says which one it
is from. It is read once when it is first needed, and can't be changed.
"""

from poetk.game_data._files import (
    Language,
    affix_limits,
    augments,
    base_items,
    class_groups,
    currency,
    essences,
    is_standard_only,
    mods,
    omens,
    picture,
    recombinable_classes,
    runeshape_pictures,
    runeshape_tile,
    runeshapes,
    skills,
    stat_lines,
    traded_items,
    translation,
    unique_picture,
    version,
    weights,
)
from poetk.game_data._item import Item, ItemMod, Rarity
from poetk.game_data._models import (
    AffixKind,
    AffixLimit,
    Augment,
    AugmentEffect,
    AugmentFits,
    AugmentLimit,
    BaseItem,
    BaseStats,
    Currency,
    Essence,
    EssenceTarget,
    Line,
    Mod,
    Omen,
    Runeshape,
    RuneshapeReward,
    SpawnTag,
    StatLine,
    StatText,
    TradedItem,
    Translation,
    Weights,
)
from poetk.game_data._rolls import corruption_mods, rollable_mods
from poetk.game_data._usage import obstacle, omens_for, usable_on

__all__ = [
    "AffixKind",
    "AffixLimit",
    "Augment",
    "AugmentEffect",
    "AugmentFits",
    "AugmentLimit",
    "BaseItem",
    "BaseStats",
    "Currency",
    "Essence",
    "EssenceTarget",
    "Item",
    "ItemMod",
    "Language",
    "Line",
    "Mod",
    "Omen",
    "Rarity",
    "Runeshape",
    "RuneshapeReward",
    "SpawnTag",
    "StatLine",
    "StatText",
    "TradedItem",
    "Translation",
    "Weights",
    "affix_limits",
    "augments",
    "base_items",
    "class_groups",
    "corruption_mods",
    "currency",
    "essences",
    "is_standard_only",
    "mods",
    "obstacle",
    "omens",
    "omens_for",
    "picture",
    "recombinable_classes",
    "rollable_mods",
    "runeshape_pictures",
    "runeshape_tile",
    "runeshapes",
    "skills",
    "stat_lines",
    "traded_items",
    "translation",
    "unique_picture",
    "usable_on",
    "version",
    "weights",
]
