"""What the game's data consists of. The files have more about each field.

Everything is read once and shared, so it can't be changed.
"""

from collections.abc import Mapping
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

type AffixKind = Literal["prefix", "suffix"]
"""The two kinds of mods that items roll."""


class _Data(BaseModel):
    """Something of the game's data."""

    model_config = ConfigDict(frozen=True)


class BaseStats(_Data):
    """The stats of armour or a weapon, with `None` for those it doesn't have."""

    armour: int | None = None
    evasion: int | None = None
    energy_shield: int | None = None
    physical_damage: tuple[int, int] | None = Field(
        default=None, description="The lowest and the highest damage."
    )
    attacks_per_second: float | None = None
    critical_hit_chance: float | None = Field(default=None, description="In percent.")


class BaseItem(_Data):
    """A type of item that can have mods, like *Iron Ring*."""

    id: str
    name: str = Field(description="Its name in English. Several can share one.")
    item_class: str = Field(
        alias="class",
        description="The id of its item class. `Translation.item_classes` names it.",
    )
    domain: str = Field(description="What kind of mods it has, see `Mod.domain`.")
    tags: tuple[str, ...] = Field(description="They decide which mods it can have.")
    level: int = Field(description="The lowest level it drops at.")
    stats: BaseStats
    skills: tuple[str, ...] = Field(
        description="The names of the skills that it grants. Unique items can grant "
        "others."
    )
    extra_affixes: Mapping[AffixKind, int] = Field(
        description="How many more prefixes and suffixes it can have than others of "
        "its rarity, below 0 for fewer. Those that it doesn't change are missing."
    )


class Line(_Data):
    """A line of text on an item, like *+(10-19) to maximum Life*."""

    text: str = Field(description="In English, with ranges of numbers.")
    stats: tuple[str, ...] = Field(description="The ids of the game's stats.")
    local: bool = Field(
        description="Whether it only affects the item itself, like a weapon's damage."
    )
    trade_id: str = Field(
        description="Its id on the trade site, which puts the kind of mod before it: "
        "``explicit.stat_3299347043``."
    )


class SpawnTag(_Data):
    """Whether a mod can appear on items with a tag."""

    tag: str
    allowed: bool


class Mod(_Data):
    """A mod that items can have. Each tier is a mod of its own."""

    id: str
    name: str = Field(
        description="What it adds to the name of magic items, if it does."
    )
    kind: Literal["prefix", "suffix", "corrupted"]
    domain: str = Field(
        description="Which items it is made for: those of the same domain. Those "
        'with "desecrated" and "conquerors", which abyssal bones and reforging add, '
        "are for all."
    )
    type: str = Field(description="What its tiers share.")
    groups: tuple[str, ...] = Field(
        description="An item can't have two mods of the same group."
    )
    level: int = Field(description="The lowest item level it can roll at.")
    tags: tuple[str, ...] = Field(description='What it is about, like "fire".')
    adds_tags: tuple[str, ...] = Field(
        description="The tags an item gets with it, which can keep others away."
    )
    lines: tuple[Line, ...]
    spawn_tags: tuple[SpawnTag, ...] = Field(
        description="Where it can appear: the first that an item has decides."
    )


class EssenceTarget(_Data):
    """What an essence adds to some item classes."""

    classes: tuple[str, ...]
    mods: tuple[str, ...] = Field(
        description="The ids of the mods, of which the item gets one."
    )
    text: str | None = Field(
        default=None, description="What the game shows instead of the mods' lines."
    )


class Essence(_Data):
    """An essence, or an alloy, which works the same."""

    id: str
    name: str
    description: str = Field(description="What it does, in the game's words.")
    upgrades_to: str | None = Field(description="The id of the next better one.")
    targets: tuple[EssenceTarget, ...]

    @property
    def needs_rare(self) -> bool:
        """Whether it changes rare items. The others make magic ones rare."""
        return not self.description.startswith("Upgrades a Magic item")


class Currency(_Data):
    """A currency, like *Exalted Orb*. Essences and omens are apart."""

    id: str
    name: str
    action: str = Field(description='What the game calls it: "add_mod_to_rare".')
    description: str = Field(description="What it does, in the game's words.")
    directions: str = Field(
        description="How to use it, in the game's words, which often say on what."
    )
    better_than: str | None = Field(
        default=None, description="The id of the one it is a better version of."
    )
    classes: tuple[str, ...] | None = Field(
        default=None,
        description="The item classes it works on, if the game lists them.",
    )
    max_item_level: int | None = None
    min_mod_level: int | None = Field(
        default=None, description="The lowest level of the mods it adds."
    )
    item_tag: str | None = Field(
        default=None,
        description="A tag that the item has while it is used, which allows more mods.",
    )
    mod_tag: str | None = Field(
        default=None, description="The tag of the mods it adds, if it only adds some."
    )
    enhances: tuple[str, ...] | None = Field(
        default=None, description="The tags of the mods that a catalyst enhances."
    )
    adds: Mapping[str, tuple[str, ...]] | None = Field(
        default=None,
        description="The mods that a liquid emotion adds, by the id of the jewel. "
        "It gets one of them.",
    )
    converts: Mapping[str, str] | None = Field(
        default=None, description="What a flux makes of which mod, by their ids."
    )


class Omen(_Data):
    """An omen, which changes what happens next, like what currency does."""

    id: str
    name: str
    description: str = Field(
        description="What it does, in the game's words. Empty if the game doesn't say."
    )


class AffixLimit(_Data):
    """How many mods items of a rarity can have."""

    prefixes: int
    suffixes: int


class AugmentLimit(_Data):
    """How many augments of a group a character can use."""

    group: str
    count: int


class AugmentFits(_Data):
    """Which unusual items an augment fits into."""

    unique: bool
    jewellery: bool
    corrupted: bool = Field(description="Also sanctified ones.")


class AugmentEffect(_Data):
    """What an augment does on some item classes."""

    classes: tuple[str, ...] | None = Field(
        default=None, description="The item classes, or `None` for all equipment."
    )
    lines: tuple[Line, ...]
    bonded: tuple[Line, ...] = Field(
        description="Lines that only work with a certain ascendancy."
    )
    item_tags: tuple[str, ...] = Field(
        default=(),
        description='Tags that the item gets, like "decay" from Katla\'s Gloom. '
        "They allow mods that need them.",
    )


class Augment(_Data):
    """What goes into the sockets of items: a rune, soul core or idol."""

    id: str
    name: str
    type: str = Field(description='The id of its type, like "Rune" or "SoulCore".')
    level: int = Field(description="The character level the item needs with it.")
    upgrades_to: str | None = Field(
        default=None, description="The id of the next better one."
    )
    limit: AugmentLimit | None = None
    socket_bound: bool = Field(description="Whether it can't be taken out again.")
    fits: AugmentFits
    effects: tuple[AugmentEffect, ...]


class TradedItem(_Data):
    """An item that players trade in bulk."""

    id: str
    name: str
    trade_id: str = Field(description="Its id on the trade site's exchange.")
    standard_only: bool = Field(
        default=False,
        description="Whether it is left over from an earlier league, so that players "
        "of challenge leagues can't get it.",
    )


class RuneshapeReward(_Data):
    """The item that a runeshape combination makes."""

    id: str
    name: str = Field(description="Its name in English, as poe.ninja has it.")


class Runeshape(_Data):
    """A runeshape combination of the Runic Remnant: runes that make a reward."""

    id: str
    runes: tuple[str, ...] = Field(
        description="The ids of its runes, in the order that the book of "
        "combinations shows them. A rune can be in it more than once."
    )
    reward: RuneshapeReward | None = Field(
        default=None,
        description="The item that it makes, unless it makes something else, which "
        "`description` says.",
    )
    description: str | None = Field(
        default=None,
        description="What it makes, in English, if it isn't an item, like \"5x Random "
        'Currency".',
    )
    count: int = Field(description="How many of the reward it makes.")
    gem_level: int | None = Field(
        default=None, description="The level of the gem it makes, if it makes one."
    )


class StatText(_Data):
    """A way the game words a line, with ``#`` for each number and its sign."""

    text: str
    negated: bool = Field(
        description="Whether the trade site counts the numbers the other way: it "
        'finds "15% reduced" by -15.'
    )


class StatLine(_Data):
    """A line that items can have, also unique items, without its numbers."""

    id: str = Field(description="Its id on the trade site, like `Line.trade_id`.")
    stats: tuple[str, ...]
    local: bool
    texts: tuple[StatText, ...]


class Weights(_Data):
    """How likely each mod is on a kind of item, compared to the others.

    These are estimates of players, by the mod's id. Mods without any are
    missing, so a chance calculated from them may be too high.
    """

    item_class: str = Field(alias="class")
    tag: str | None = None
    base_item: str | None = None
    measured: Mapping[str, int]
    borrowed: Mapping[str, int] = Field(
        description="Those only known from other kinds of items: less certain."
    )


class Translation(_Data):
    """The game's names and texts in one language, by the ids of the other data."""

    words: Mapping[str, str] = Field(
        description="What the game writes around names and mods, like *Item Level*."
    )
    item_classes: Mapping[str, str]
    items: Mapping[str, str]
    mods: Mapping[str, tuple[str, ...]] = Field(
        description="A mod has several names if they depend on the item's name."
    )
    stats: Mapping[str, tuple[StatText, ...]]
    skills: Mapping[str, str]
