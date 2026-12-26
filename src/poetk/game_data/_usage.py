"""What can be used on which item.

The game's data says which item classes some currency is for. Which rarity an
item needs, whether it has to be corrupted and what an omen changes is only in
the descriptions and directions, so the rules here are written by hand: one for
each action of currency, and one for each omen. The tests compare these texts
with those that the rules were written for, so that changes of the game are
noticed.
"""

from collections.abc import Callable, Iterable, Mapping, Sequence, Set
from dataclasses import dataclass
from functools import cache

from poetk.game_data._files import (
    augments,
    class_groups,
    currency,
    essences,
    mods,
    omens,
    recombinable_classes,
    translation,
)
from poetk.game_data._item import AFFIX_KINDS, JEWEL, Item, ItemMod, Rarity
from poetk.game_data._models import (
    AffixKind,
    Augment,
    Currency,
    Essence,
    Mod,
    Omen,
)
from poetk.game_data._rolls import rollable_mods

type _Need = Callable[[Item, int], str | None]
"""Says why an item can't be used, or `None` if it can. The number is the
lowest level of the mods that are added, see `Currency.min_mod_level`."""

CASTER_WEAPONS = frozenset({"Wand", "Staff", "Sceptre"})
FLASKS = frozenset({"LifeFlask", "ManaFlask"})
COIN_DOMAIN = "assassin_coin"
FRACTURABLE_MODS = 4
"""How many mods that can be fractured an item needs to have one fractured."""
CRAFTED_MODS = 1
"""How many crafted mods an item can have, if no rune allows more."""


def _rarity(*rarities: Rarity) -> _Need:
    names = " or ".join(rarity.lower() for rarity in rarities)

    def need(item: Item, min_mod_level: int) -> str | None:
        if item.rarity in rarities:
            return None
        return f"It needs a {names} item, and this one is {item.rarity.lower()}."

    return need


_normal = _rarity(Rarity.NORMAL)
_normal_or_magic = _rarity(Rarity.NORMAL, Rarity.MAGIC)
_magic = _rarity(Rarity.MAGIC)
_magic_or_rare = _rarity(Rarity.MAGIC, Rarity.RARE)
_rare = _rarity(Rarity.RARE)
_unique = _rarity(Rarity.UNIQUE)


def _not_unique(item: Item, min_mod_level: int) -> str | None:
    if item.rarity is Rarity.UNIQUE:
        return "It can't be used on unique items."
    return None


def _can_be_rare(item: Item, min_mod_level: int) -> str | None:
    is_flask = item.base.item_class in class_groups()["flask"]
    if is_flask or item.base.domain == COIN_DOMAIN:
        return f"{_class_name(item)} can't be rare."
    return None


def _gains(
    rarity: Rarity | None = None, kinds: Iterable[AffixKind] = ("prefix", "suffix")
) -> _Need:
    """The item can get another mod of ``kinds``, once it is of ``rarity``."""
    kinds = frozenset(kinds)
    wanted = _affix(kinds)

    def need(item: Item, min_mod_level: int) -> str | None:
        free = item.free_affixes(rarity) & kinds
        if not free:
            return f"The item has no room for another {wanted}."
        rollable = rollable_mods(
            item.base,
            item.level,
            [mod.mod for mod in item.mods],
            min_mod_level=min_mod_level,
        )
        if not any(mod.kind in free for mod in rollable):
            return f"No {wanted} that it could add can roll on the item."
        return None

    return need


def _loses(*kinds: AffixKind) -> _Need:
    """The item has a mod of ``kinds`` that can be removed."""

    def need(item: Item, min_mod_level: int) -> str | None:
        if any(mod.mod.kind in kinds for mod in _removable(item)):
            return None
        return f"The item has no {_affix(kinds)} that can be removed."

    return need


_loses_any = _loses("prefix", "suffix")
_loses_prefix = _loses("prefix")
_loses_suffix = _loses("suffix")


def _rerolls(item: Item, min_mod_level: int) -> str | None:
    """One of the item's mods can be replaced by a random one."""
    gains = _gains()
    results = [gains(item.without(mod), min_mod_level) for mod in _removable(item)]
    return None if None in results else next(iter(results), None)


def _fracturable(item: Item, min_mod_level: int) -> str | None:
    if any(mod.fractured for mod in item.mods):
        return "The item already has a fractured mod."
    if sum(not mod.desecrated for mod in _affixes(item)) < FRACTURABLE_MODS:
        return f"The item needs {FRACTURABLE_MODS} mods that can be fractured."
    return None


def _not_fractured(item: Item, min_mod_level: int) -> str | None:
    if any(mod.fractured for mod in item.mods):
        return "It can't be used on items with a fractured mod."
    return None


def _not_desecrated(item: Item, min_mod_level: int) -> str | None:
    if any(mod.desecrated for mod in item.mods):
        return "The item already has a desecrated mod."
    return None


def _room_for_crafted(item: Item, min_mod_level: int) -> str | None:
    crafted = sum(mod.crafted for mod in item.mods)
    if crafted < CRAFTED_MODS + item.extra_crafted_mods:
        return None
    if crafted == 1:
        return "The item already has a crafted mod."
    return f"The item already has {crafted} crafted mods."


def _loses_desecrated(item: Item, min_mod_level: int) -> str | None:
    if any(mod.desecrated for mod in _removable(item)):
        return None
    return "The item has no desecrated mod that can be removed."


def _enchanted(item: Item, min_mod_level: int) -> str | None:
    if any(mod.mod.kind == "corrupted" for mod in item.mods):
        return None
    return "The item has no corruption enchantment."


def _has_tagged_mod(item: Item, min_mod_level: int) -> str | None:
    if any(mod.mod.tags for mod in _affixes(item)):
        return None
    return "The item has no mod whose type another one could have."


def _high_enough(item: Item, min_mod_level: int) -> str | None:
    if item.level < min_mod_level:
        return f"It needs an item level of {min_mod_level}."
    return None


def _equipment(item: Item, min_mod_level: int) -> str | None:
    return None if item.base.domain == "item" else _wrong_class(item)


def _equipment_or_jewel(item: Item, min_mod_level: int) -> str | None:
    if item.base.item_class == JEWEL:
        return None
    return _equipment(item, min_mod_level)


def _waystone(item: Item, min_mod_level: int) -> str | None:
    return None if item.base.domain == "area" else _wrong_class(item)


def _not_tablet(item: Item, min_mod_level: int) -> str | None:
    return _wrong_class(item) if item.base.domain == "tablet" else None


def _takes_catalysts(item: Item, min_mod_level: int) -> str | None:
    catalysts = (used for used in currency().values() if used.enhances is not None)
    if any(item.base.item_class in (used.classes or ()) for used in catalysts):
        return None
    return _wrong_class(item)


def _grants_skill(item: Item, min_mod_level: int) -> str | None:
    # The data doesn't have the skills of unique items.
    if item.base.skills or item.rarity is Rarity.UNIQUE:
        return _equipment(item, min_mod_level)
    return f"{item.base.name} doesn't grant a skill."


def _recombinable(item: Item, min_mod_level: int) -> str | None:
    if item.base.item_class in recombinable_classes():
        return None
    return f"{_class_name(item)} can't be recombined."


def _affixes(item: Item) -> Sequence[ItemMod]:
    return [mod for mod in item.mods if mod.mod.kind != "corrupted"]


def _removable(item: Item) -> Sequence[ItemMod]:
    return [mod for mod in _affixes(item) if not mod.fractured]


def _affix(kinds: Iterable[AffixKind]) -> str:
    """What to call a mod of ``kinds``: *prefix*, *suffix* or *mod*."""
    kinds = list(kinds)
    return kinds[0] if len(kinds) == 1 else "mod"


def _class_name(item: Item) -> str:
    return translation().item_classes[item.base.item_class]


def _wrong_class(item: Item) -> str:
    return f"It can't be used on {_class_name(item)}."


@dataclass(frozen=True)
class _Rule:
    """What an action of currency needs."""

    needs: tuple[_Need, ...] = ()
    groups: tuple[str, ...] = ()
    """The groups of item classes it is for, see `class_groups`."""
    classes: frozenset[str] = frozenset()
    """The other item classes it is for. Without any and without groups, it is
    for those that the currency lists, or for all."""
    corrupted: bool | None = False
    """Whether the item must be corrupted, or `None` if it doesn't matter."""


_DESECRATES = _Rule((_rare, _not_desecrated))
_FORGEMARK = _Rule((_magic_or_rare, _not_fractured, _high_enough, _loses_any))
_UPGRADES_MOD = _Rule((_magic_or_rare, _not_fractured, _loses_any))
_FORGEMARK_JEWEL = _Rule((_rare, _not_fractured, _high_enough, _loses_any))
_BLOODMARK = _Rule((_magic_or_rare, _not_fractured, _high_enough, _loses_suffix))
_FLUX = _Rule((_magic_or_rare,))  # What it converts is in the data.
_WEAPONS_AND_QUIVERS = CASTER_WEAPONS | {"Quiver"}
_SACRIFICE = (_rare, _enchanted, _loses_any)

DESECRATE_WEAPON = (
    "abyssal_bench_ticket_weapon_low",
    "abyssal_bench_ticket_weapon",
    "abyssal_bench_ticket_weapon_high",
)
DESECRATE_JEWELLERY = (
    "abyssal_bench_ticket_jewellery_low",
    "abyssal_bench_ticket_jewellery",
    "abyssal_bench_ticket_jewellery_high",
)
DESECRATE = (
    *DESECRATE_WEAPON,
    *DESECRATE_JEWELLERY,
    "abyssal_bench_ticket_armour_low",
    "abyssal_bench_ticket_armour",
    "abyssal_bench_ticket_armour_high",
    "abyssal_bench_ticket_jewel",
    "abyssal_bench_ticket_waystone",
)

RULES: Mapping[str, _Rule] = {
    "transmute_to_magic": _Rule((_normal, _gains(Rarity.MAGIC))),
    "add_mod_to_magic": _Rule((_magic, _gains())),
    "transmute_to_rare": _Rule((_normal_or_magic, _can_be_rare)),
    "upgrade_magic_to_rare": _Rule((_magic, _can_be_rare, _gains(Rarity.RARE))),
    "add_mod_to_rare": _Rule((_rare, _gains())),
    "reroll": _Rule((_rare, _loses_any, _rerolls)),
    "remove_random_mod": _Rule((_magic_or_rare, _loses_any)),
    "reroll_mod_values": _Rule((_rarity(Rarity.MAGIC, Rarity.RARE, Rarity.UNIQUE),)),
    "fracture_random_mod": _Rule((_rare, _fracturable)),
    "transmute_to_unique": _Rule((_normal,)),
    "corrupt_item": _Rule((_not_tablet,)),
    "duplicate": _Rule((_equipment_or_jewel, _not_unique)),
    "hinekoras_lock": _Rule(),
    "add_equipment_socket": _Rule(
        groups=("martial_weapon", "armour"), classes=frozenset({"Wand", "Staff"})
    ),
    "set_skill_gem_level_20": _Rule((_grants_skill,)),
    # Quality
    "add_weapon_quality": _Rule(groups=("martial_weapon",)),
    "add_armour_quality": _Rule(groups=("armour",)),
    "add_magic_item_quality": _Rule(classes=CASTER_WEAPONS),
    "add_flask_quality": _Rule(classes=FLASKS),
    "add_alternate_quality": _Rule(),
    "incursion_martial_weapon_quality": _Rule(groups=("martial_weapon",)),
    "incursion_armour_quality": _Rule(groups=("armour",)),
    "incursion_caster_weapon_quality": _Rule(classes=CASTER_WEAPONS),
    "incursion_jewellery_quality": _Rule(classes=frozenset({"Ring", "Amulet"})),
    # What changes corrupted items
    "incursion_corrupt_equipment": _Rule(corrupted=True),
    "incursion_corrupt_tablet": _Rule(),
    "incursion_mutate_unique": _Rule((_equipment_or_jewel, _unique), corrupted=None),
    "incursion_mutate_corruption_enchant_weapon": _Rule(
        _SACRIFICE, ("martial_weapon",), _WEAPONS_AND_QUIVERS, corrupted=True
    ),
    "incursion_mutate_corruption_enchant_armour": _Rule(
        _SACRIFICE, ("armour",), corrupted=True
    ),
    "incursion_mutate_corruption_enchant_jewellery": _Rule(
        _SACRIFICE, ("jewellery",), corrupted=True
    ),
    "incursion_mutate_corruption_enchant_jewel": _Rule(
        _SACRIFICE, classes=frozenset({JEWEL}), corrupted=True
    ),
    "incursion_extract_all_socketables_currency": _Rule((_equipment,), corrupted=None),
    "apply_incubator": _Rule((_rare, _loses_any), ("jewellery",), corrupted=True),
    # Liquid emotions and fluxes
    "use_liquid_emotion": _Rule((_rare, _room_for_crafted)),
    "use_liquid_emotion_then_fracture": _Rule(
        (_rare, _room_for_crafted, _not_fractured)
    ),
    "convert_elemental_resists_to_fire": _FLUX,
    "convert_elemental_resists_to_cold": _FLUX,
    "convert_elemental_resists_to_lightning": _FLUX,
    "convert_elemental_resists_to_chaos": _FLUX,
    # Abyssal bones
    **dict.fromkeys(DESECRATE, _DESECRATES),
    # Reforging
    "conquerors_reforge_weapon_low": _FORGEMARK,
    "conquerors_reforge_weapon": _FORGEMARK,
    "conquerors_reforge_weapon_high": _FORGEMARK,
    "conquerors_reforge_weapon_mod_tier": _UPGRADES_MOD,
    "conquerors_reforge_armour_low": _FORGEMARK,
    "conquerors_reforge_armour": _FORGEMARK,
    "conquerors_reforge_armour_high": _FORGEMARK,
    "conquerors_reforge_armour_mod_tier": _UPGRADES_MOD,
    "conquerors_reforge_jewellery_low": _FORGEMARK,
    "conquerors_reforge_jewellery": _FORGEMARK,
    "conquerors_reforge_jewellery_high": _FORGEMARK,
    "conquerors_reforge_jewellery_mod_tier": _UPGRADES_MOD,
    "conquerors_reforge_jewel": _FORGEMARK_JEWEL,
    "conquerors_reforge_karui": _BLOODMARK,
    "conquerors_reforge_ezomyte": _BLOODMARK,
    "conquerors_reforge_maraketh": _BLOODMARK,
    "conquerors_reforge_vampire_jewellery": _BLOODMARK,
}
"""What currency needs, by `Currency.action`."""

IDENTIFY = "identify"
"""The action of the Scroll of Wisdom, the only one for unidentified items."""

OTHER_USES: Mapping[str, str] = {
    "add_gem_quality": "skill gems",
    "add_skill_gem_socket_3": "skill gems",
    "add_skill_gem_socket_4": "skill gems",
    "add_skill_gem_socket_5": "skill gems",
    "set_kalguuran_skill_gem_level": "skill gems",
    "incursion_corrupt_skill_gem": "skill gems",
    "incursion_modify_soul_core": "soul cores",
    "add_simulacrum": "maps on the Atlas",
    "add_wildwood": "maps on the Atlas",
    "apply_blood_moon_to_castle": "castles",
    "reroll_expedition2_remnant": "runic remnants",
    "strongbox_key": "strongboxes",
}
"""What currency is for that isn't used on items with mods, by its action."""


@dataclass(frozen=True)
class _OmenRule:
    """What an omen changes, and what it needs of the item for that."""

    changes: tuple[str, ...]
    """The actions of the currency it changes, or `RARE_ESSENCE`."""
    needs: tuple[_Need, ...] = ()


RARE_ESSENCE = "rare_essence"
"""Stands for the essences and alloys that change rare items, which have no
action of their own."""

_OMEN = "Metadata/Items/Currency/Omen"

OMEN_RULES: Mapping[str, _OmenRule] = {
    f"{_OMEN}OnChaosLowestLevelMod": _OmenRule(("reroll",)),
    f"{_OMEN}OnChaosPrefix": _OmenRule(("reroll",), (_loses_prefix,)),
    f"{_OMEN}OnChaosSuffix": _OmenRule(("reroll",), (_loses_suffix,)),
    f"{_OMEN}OnChaosMapItemRarity": _OmenRule(("reroll",), (_waystone,)),
    f"{_OMEN}OnChaosMapPackSize": _OmenRule(("reroll",), (_waystone,)),
    f"{_OMEN}OnChaosMapMonsterRarity": _OmenRule(("reroll",), (_waystone,)),
    f"{_OMEN}OnChaosMapMonsterEffectiveness": _OmenRule(("reroll",), (_waystone,)),
    f"{_OMEN}OnAlchemyMaximumPrefixes": _OmenRule(("transmute_to_rare",)),
    f"{_OMEN}OnAlchemyMaximumSuffixes": _OmenRule(("transmute_to_rare",)),
    f"{_OMEN}OnRegalPrefix": _OmenRule(
        ("upgrade_magic_to_rare",), (_gains(Rarity.RARE, ["prefix"]),)
    ),
    f"{_OMEN}OnRegalSuffix": _OmenRule(
        ("upgrade_magic_to_rare",), (_gains(Rarity.RARE, ["suffix"]),)
    ),
    f"{_OMEN}OnRegalAddExistingModType": _OmenRule(
        ("upgrade_magic_to_rare",), (_has_tagged_mod,)
    ),
    f"{_OMEN}OnExaltAddTwoMods": _OmenRule(("add_mod_to_rare",)),
    f"{_OMEN}OnExaltAddPrefixes": _OmenRule(
        ("add_mod_to_rare",), (_gains(kinds=["prefix"]),)
    ),
    f"{_OMEN}OnExaltAddSuffixes": _OmenRule(
        ("add_mod_to_rare",), (_gains(kinds=["suffix"]),)
    ),
    f"{_OMEN}OnExaltAddExistingModType": _OmenRule(
        ("add_mod_to_rare",), (_has_tagged_mod,)
    ),
    f"{_OMEN}OnExaltConsumeQuality": _OmenRule(
        ("add_mod_to_rare",), (_takes_catalysts,)
    ),
    f"{_OMEN}OnAnnulRemoveTwoMods": _OmenRule(("remove_random_mod",)),
    f"{_OMEN}OnAnnulRemovePrefixes": _OmenRule(
        ("remove_random_mod",), (_loses_prefix,)
    ),
    f"{_OMEN}OnAnnulRemoveSuffixes": _OmenRule(
        ("remove_random_mod",), (_loses_suffix,)
    ),
    f"{_OMEN}OnAnnulRemoveAbyssMod": _OmenRule(
        ("remove_random_mod",), (_loses_desecrated,)
    ),
    f"{_OMEN}OnDivineRerollImplicits": _OmenRule(("reroll_mod_values",)),
    f"{_OMEN}OnDivineSanctify": _OmenRule(("reroll_mod_values",), (_rare,)),
    f"{_OMEN}OnChanceNotDestroy": _OmenRule(("transmute_to_unique",)),
    f"{_OMEN}OnChanceAncientOrb": _OmenRule(("transmute_to_unique",)),
    f"{_OMEN}OnVaalRemoveDoNothingOutcome": _OmenRule(("corrupt_item",)),
    f"{_OMEN}OnPerfectEssencePrefix": _OmenRule((RARE_ESSENCE,), (_loses_prefix,)),
    f"{_OMEN}OnPerfectEssenceSuffix": _OmenRule((RARE_ESSENCE,), (_loses_suffix,)),
    f"{_OMEN}OnAbyssGuarenteeLichTypeMod1": _OmenRule(
        (*DESECRATE_WEAPON, *DESECRATE_JEWELLERY)
    ),
    f"{_OMEN}OnAbyssGuarenteeLichTypeMod2": _OmenRule(
        (*DESECRATE_WEAPON, *DESECRATE_JEWELLERY)
    ),
    f"{_OMEN}OnAbyssGuarenteeLichTypeMod3": _OmenRule(
        (*DESECRATE_WEAPON, *DESECRATE_JEWELLERY)
    ),
    f"{_OMEN}OnAbyssAddPrefixes": _OmenRule(DESECRATE),
    f"{_OMEN}OnAbyssAddSuffixes": _OmenRule(DESECRATE),
    f"{_OMEN}OnAbyssRerollOptions": _OmenRule(DESECRATE),
    f"{_OMEN}OnAbyssVeilAllAndCorrupt": _OmenRule(DESECRATE),
    # The game doesn't describe it. It is for recombining, not for currency.
    f"{_OMEN}Recombination": _OmenRule((), (_recombinable,)),
}
"""The omens for crafting, by their id."""

_LOGBOOK = "Metadata/Items/Expedition/Expedition2Logbook"

OTHER_OMENS: Set[str] = frozenset(
    {
        f"{_LOGBOOK}Special",
        f"{_LOGBOOK}Medved",
        f"{_LOGBOOK}Vorana",
        f"{_LOGBOOK}Uhtred",
        f"{_LOGBOOK}Olroth",
        f"{_OMEN}OnLowLifeRecoverCharges",
        f"{_OMEN}OnLowLifeFullyHeal",
        f"{_OMEN}OnDeathPreventExpLoss",
        f"{_OMEN}ShrineAdditionalEffect",
        f"{_OMEN}StrongboxOpenableAgain",
        f"{_OMEN}TormentedMonsterReleased",
        f"{_OMEN}RogueExileSummonsPartyMember",
        f"{_OMEN}GambleNoGoldCost",
        f"{_OMEN}SellVendorRandomise",
    }
)
"""The omens that don't change crafting."""


def obstacle(used_id: str, item: Item) -> str | None:
    """Why something can't be used on ``item``, or `None` if it can.

    This doesn't know everything: an item can have the most quality or sockets
    already, tablets need an Atlas passive skill for some currency, and a Vaal
    Cultivation Orb only works on corrupted unique items if they are Vaal ones.

    Args:
        used_id: The id of a currency, an essence, an omen or an augment. An
            omen can be used if what it changes can be.
        item: The item. As nobody knows the mods of an unidentified one, only a
            Scroll of Wisdom can be used on it.

    Returns:
        The reason as a sentence, like *It needs a rare item, and this one is
        magic.*

    Raises:
        KeyError: If nothing to use has the id ``used_id``.
    """
    if used_id in augments():
        return _augment_obstacle(augments()[used_id], item)
    if used_id in omens():
        return _omen_obstacle(used_id, item)
    if used_id in essences():
        return _essence_obstacle(essences()[used_id], item)
    return _currency_obstacle(currency()[used_id], item)


def usable_on(item: Item) -> Sequence[str]:
    """The ids of all currency, essences, omens and augments for ``item``.

    See `obstacle`.
    """
    ids = (*currency(), *essences(), *omens(), *augments())
    return [used_id for used_id in ids if obstacle(used_id, item) is None]


def omens_for(used_id: str) -> Sequence[Omen]:
    """The omens that change what the currency or essence ``used_id`` does."""
    return [
        omens()[omen_id]
        for omen_id, rule in OMEN_RULES.items()
        if used_id in _changed_by(rule)
    ]


def _currency_obstacle(used: Currency, item: Item) -> str | None:
    if used.action in OTHER_USES:
        return f"It is for {OTHER_USES[used.action]}."
    if used.action == IDENTIFY:
        return "The item is already identified." if item.identified else None
    rule = RULES[used.action]
    return (
        _class_obstacle(used, rule, item)
        or _state_obstacle(item, rule.corrupted)
        or _data_obstacle(used, item)
        or _first(rule.needs, item, used.min_mod_level or 0)
        or _swap_obstacle(used, item)
    )


def _class_obstacle(used: Currency, rule: _Rule, item: Item) -> str | None:
    classes = rule.classes.union(*(class_groups()[group] for group in rule.groups))
    classes = classes or used.classes
    if classes is None or item.base.item_class in classes:
        return None
    return _wrong_class(item)


def _state_obstacle(item: Item, corrupted: bool | None = False) -> str | None:
    """Whether the item can't be changed at all."""
    if not item.identified:
        return "The item isn't identified."
    if item.mirrored:
        return "The item is mirrored."
    if item.sanctified:
        return "The item is sanctified."
    if corrupted is False and item.corrupted:
        return "The item is corrupted."
    if corrupted is True and not item.corrupted:
        return "The item isn't corrupted."
    return None


def _data_obstacle(used: Currency, item: Item) -> str | None:
    """What the game's data says against it, besides the item class."""
    if used.max_item_level is not None and item.level > used.max_item_level:
        return f"It only works up to item level {used.max_item_level}."
    if used.adds is not None and item.base.id not in used.adds:
        return f"It can't be used on {item.base.name}."
    if used.converts is not None and not any(
        mod.mod.id in used.converts for mod in _removable(item)
    ):
        return "The item has no resistance that it can change."
    return None


def _swap_obstacle(used: Currency, item: Item) -> str | None:
    """A liquid emotion replaces a prefix by a prefix, or a suffix by a suffix."""
    if used.adds is None:
        return None
    added = {mods()[mod_id].kind for mod_id in used.adds[item.base.id]}
    return _loses(*(kind for kind in AFFIX_KINDS if kind in added))(item, 0)


def _essence_obstacle(used: Essence, item: Item) -> str | None:
    added = [
        mods()[mod_id]
        for target in used.targets
        if item.base.item_class in target.classes
        for mod_id in target.mods
    ]
    if not added:
        return _wrong_class(item)
    needs = (_rare, _loses_any) if used.needs_rare else (_magic, _lacks_one_of(added))
    return _state_obstacle(item) or _first((*needs, _room_for_crafted), item)


def _lacks_one_of(added: Sequence[Mod]) -> _Need:
    """The item has no mod that keeps every one of ``added`` away."""

    def need(item: Item, min_mod_level: int) -> str | None:
        taken = {group for mod in item.mods for group in mod.mod.groups}
        if any(taken.isdisjoint(mod.groups) for mod in added):
            return None
        return "The item already has a mod like the one it adds."

    return need


def _omen_obstacle(omen_id: str, item: Item) -> str | None:
    if omen_id in OTHER_OMENS:
        return "It isn't for crafting."
    rule = OMEN_RULES[omen_id]
    changed = _changed_by(rule)
    obstacles = [obstacle(used_id, item) for used_id in changed]
    if not changed:
        obstacles = [_state_obstacle(item)]
    if None not in obstacles:
        return obstacles[0]
    return _first(rule.needs, item)


@cache
def _changed_by(rule: _OmenRule) -> Sequence[str]:
    """The ids of the currency and essences that an omen changes."""
    changed = [key for key, used in currency().items() if used.action in rule.changes]
    if RARE_ESSENCE in rule.changes:
        changed += [key for key, used in essences().items() if used.needs_rare]
    return tuple(changed)


def _augment_obstacle(used: Augment, item: Item) -> str | None:
    if _equipment(item, 0) is not None or not any(
        effect.classes is None or item.base.item_class in effect.classes
        for effect in used.effects
    ):
        return _wrong_class(item)
    if item.base.item_class in class_groups()["jewellery"] and not used.fits.jewellery:
        return _wrong_class(item)
    if item.rarity is Rarity.UNIQUE and not used.fits.unique:
        return "It can't be used on unique items."
    if (item.corrupted or item.sanctified) and not used.fits.corrupted:
        return "It can't be used on corrupted or sanctified items."
    return None


def _first(needs: Iterable[_Need], item: Item, min_mod_level: int = 0) -> str | None:
    """The first reason that ``needs`` have against ``item``."""
    reasons = (need(item, min_mod_level) for need in needs)
    return next((reason for reason in reasons if reason is not None), None)
