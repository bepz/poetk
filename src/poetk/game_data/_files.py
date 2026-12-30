"""Reading the files that poetk ships, each once when it is first needed."""

import json
from collections.abc import Mapping, Sequence
from enum import StrEnum
from functools import cache
from pathlib import Path
from types import MappingProxyType
from typing import Any

from pydantic import BaseModel

from poetk.game_data._models import (
    AffixLimit,
    Augment,
    BaseItem,
    Currency,
    Essence,
    Mod,
    Omen,
    Runeshape,
    StatLine,
    TradedItem,
    Translation,
    Weights,
)

FOLDER = Path(__file__).with_name("files")


class Language(StrEnum):
    """A language of the game."""

    ENGLISH = "English"
    FRENCH = "French"
    GERMAN = "German"
    JAPANESE = "Japanese"
    KOREAN = "Korean"
    PORTUGUESE = "Portuguese"
    RUSSIAN = "Russian"
    SPANISH = "Spanish"
    THAI = "Thai"
    TRADITIONAL_CHINESE = "Traditional Chinese"
    TURKISH = "Turkish"


def _read(name: str) -> dict[str, Any]:
    """The content of the file ``name``, without its ending."""
    return json.loads((FOLDER / f"{name}.json").read_bytes())


def _by_id[T: BaseModel](model: type[T], content: Mapping[str, Any]) -> Mapping[str, T]:
    """``content`` as ``model``, whose ``id`` is the key."""
    return MappingProxyType(
        {
            key: model.model_validate({"id": key, **fields})
            for key, fields in content.items()
        }
    )


@cache
def version() -> str:
    """The version of the game that the data is from, like ``1.0.0c``."""
    return _read("base_items")["version"]


@cache
def base_items() -> Mapping[str, BaseItem]:
    """The types of items that can have mods, by their id."""
    return _by_id(BaseItem, _read("base_items")["items"])


@cache
def mods() -> Mapping[str, Mod]:
    """The mods of items, by their id, also those that only currency adds.

    Use `rollable_mods` for those that can appear on an item.
    """
    files = ("mods", "essences", "crafting")
    return MappingProxyType(
        {
            key: mod
            for file in files
            for key, mod in _by_id(Mod, _read(file)["mods"]).items()
        }
    )


@cache
def essences() -> Mapping[str, Essence]:
    """The essences and alloys, by the id of their item."""
    return _by_id(Essence, _read("essences")["essences"])


@cache
def currency() -> Mapping[str, Currency]:
    """The currency, by the id of its item."""
    return _by_id(Currency, _read("crafting")["currency"])


@cache
def omens() -> Mapping[str, Omen]:
    """The omens, by the id of their item."""
    return _by_id(Omen, _read("crafting")["omens"])


@cache
def affix_limits() -> Mapping[str, AffixLimit]:
    """How many mods items can have, by rarity. Jewels can have fewer."""
    rarities = _read("crafting")["rarities"]
    return MappingProxyType(
        {rarity: AffixLimit.model_validate(limit) for rarity, limit in rarities.items()}
    )


@cache
def class_groups() -> Mapping[str, frozenset[str]]:
    """The item classes that the game means by a group, like ``armour``.

    The groups are ``martial_weapon``, ``armour``, ``jewellery`` and ``flask``.
    """
    groups = _read("crafting")["class_groups"]
    return MappingProxyType(
        {name: frozenset(classes) for name, classes in groups.items()}
    )


@cache
def recombinable_classes() -> frozenset[str]:
    """The item classes that can be recombined."""
    return frozenset(_read("crafting")["recombinable_classes"])


@cache
def augments() -> Mapping[str, Augment]:
    """The runes, soul cores and others for sockets, by the id of their item."""
    return _by_id(Augment, _read("augments")["augments"])


@cache
def traded_items() -> Mapping[str, TradedItem]:
    """The currency and other items that players trade in bulk, by their id."""
    return _by_id(TradedItem, _read("exchange")["items"])


def is_standard_only(item_id: str) -> bool:
    """Whether players can only get an item in permanent leagues, like *Standard*.

    It is left over from an earlier league. This is only known of `traded_items`:
    it is False for all others. See `League.is_permanent` in `poetk.leagues`.
    """
    item = traded_items().get(item_id)
    return item is not None and item.standard_only


@cache
def stat_lines() -> Mapping[str, StatLine]:
    """Every line that items can have, by its id on the trade site."""
    return _by_id(StatLine, _read("stats")["stats"])


@cache
def skills() -> Mapping[str, str]:
    """The names of the skills that items grant, by their id on the trade site."""
    return MappingProxyType(_read("stats")["skills"])


@cache
def translation(language: Language = Language.ENGLISH) -> Translation:
    """The game's names and texts in ``language``."""
    return Translation.model_validate(_read(f"translations/{language}"))


@cache
def _all_weights() -> tuple[Weights, ...]:
    return tuple(Weights.model_validate(item) for item in _read("weights")["items"])


def weights(base: BaseItem) -> Weights | None:
    """How likely each mod is on items of the type ``base``, if it is known.

    The game doesn't say, so these are estimates that Krakenbul and the
    Prohibited Library Discord measured in patch 0.4, from poe2db. Unlike the
    other data, they are under CC BY-NC-SA 3.0: name both where you show
    them, and don't use them commercially.
    """
    return next(
        (
            entry
            for entry in _all_weights()
            if entry.item_class == base.item_class
            and entry.tag in (None, *base.tags)
            and entry.base_item in (None, base.name)
        ),
        None,
    )


@cache
def _pictures() -> Mapping[str, str]:
    return _read("pictures")["pictures"]


def picture(item_id: str) -> Path | None:
    """The PNG file with the picture of an item, if there is one.

    There are pictures of the `traded_items` and of tablets. `unique_picture`
    has those of unique items.
    """
    path = _pictures().get(item_id)
    return None if path is None else FOLDER / path


@cache
def _unique_pictures() -> Mapping[str, Sequence[str]]:
    return _read("pictures")["uniques"]


def unique_picture(name: str) -> Path | None:
    """The PNG file with the picture of a unique item, by its English name.

    It is `None` if there is none, or if the name doesn't tell which: a few
    unique items, like Grand Spectrum, have several versions with a picture each.
    """
    paths = _unique_pictures().get(name, ())
    return FOLDER / paths[0] if len(paths) == 1 else None


@cache
def runeshapes() -> Mapping[str, Runeshape]:
    """The runeshape combinations of the Runic Remnant, by their id."""
    return _by_id(Runeshape, _read("runeshapes")["recipes"])


@cache
def runeshape_pictures() -> Mapping[str, Path]:
    """The PNG files of the runes as the book of runeshape combinations shows them.

    They are by the id of the rune, and go on top of `runeshape_tile`. Runes can
    share a picture. They are as large as the game shows them on a screen 2160
    pixels high, unless the player changed the size of the interface.
    """
    runes = _read("runeshapes")["runes"]
    return MappingProxyType({rune: FOLDER / path for rune, path in runes.items()})


def runeshape_tile() -> Path:
    """The PNG file of the tile that the book shows each rune on."""
    return FOLDER / _read("runeshapes")["tile"]
