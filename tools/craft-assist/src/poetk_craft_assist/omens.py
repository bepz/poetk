"""What omens change about the currency that is used next.

The game only says it in words, so the effects here are written by hand. Omens that
are missing don't change which mods an item loses or gets, or leave open how.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass, fields
from typing import Any

from poetk import game_data


@dataclass(frozen=True)
class OmenEffect:
    """What one or more omens change. The default of each field is no change."""

    adds: game_data.AffixKind | None = None
    """The only kind of mod that is added."""
    removes: game_data.AffixKind | None = None
    """The only kind of mod that is removed."""
    removes_lowest: bool = False
    """Whether the mod with the lowest level is removed."""
    removes_desecrated: bool = False
    """Whether only desecrated mods are removed."""
    twice: bool = False
    """Whether two mods are added or removed instead of one."""
    maximum: game_data.AffixKind | None = None
    """The kind of mod of which the item gets as many as it can have."""
    same_type: bool = False
    """Whether only mods are added that are about the same as one on the item."""
    lord: str | None = None
    """The tag of the mods of which an abyssal bone offers one for certain."""
    replaces_all: bool = False
    """Whether an abyssal bone replaces all mods."""

    def changes(self) -> dict[str, Any]:
        """The fields that it changes, with their values."""
        values = {field.name: getattr(self, field.name) for field in fields(self)}
        return {name: value for name, value in values.items() if value}


_OMEN = "Metadata/Items/Currency/Omen"

EFFECTS: Mapping[str, OmenEffect] = {
    f"{_OMEN}OnAlchemyMaximumPrefixes": OmenEffect(maximum="prefix"),
    f"{_OMEN}OnAlchemyMaximumSuffixes": OmenEffect(maximum="suffix"),
    f"{_OMEN}OnRegalPrefix": OmenEffect(adds="prefix"),
    f"{_OMEN}OnRegalSuffix": OmenEffect(adds="suffix"),
    f"{_OMEN}OnRegalAddExistingModType": OmenEffect(same_type=True),
    f"{_OMEN}OnExaltAddTwoMods": OmenEffect(twice=True),
    f"{_OMEN}OnExaltAddPrefixes": OmenEffect(adds="prefix"),
    f"{_OMEN}OnExaltAddSuffixes": OmenEffect(adds="suffix"),
    f"{_OMEN}OnExaltAddExistingModType": OmenEffect(same_type=True),
    f"{_OMEN}OnChaosLowestLevelMod": OmenEffect(removes_lowest=True),
    f"{_OMEN}OnChaosPrefix": OmenEffect(removes="prefix"),
    f"{_OMEN}OnChaosSuffix": OmenEffect(removes="suffix"),
    f"{_OMEN}OnAnnulRemoveTwoMods": OmenEffect(twice=True),
    f"{_OMEN}OnAnnulRemovePrefixes": OmenEffect(removes="prefix"),
    f"{_OMEN}OnAnnulRemoveSuffixes": OmenEffect(removes="suffix"),
    f"{_OMEN}OnAnnulRemoveAbyssMod": OmenEffect(removes_desecrated=True),
    f"{_OMEN}OnPerfectEssencePrefix": OmenEffect(removes="prefix"),
    f"{_OMEN}OnPerfectEssenceSuffix": OmenEffect(removes="suffix"),
    f"{_OMEN}OnAbyssGuarenteeLichTypeMod1": OmenEffect(lord="ulaman_mod"),
    f"{_OMEN}OnAbyssGuarenteeLichTypeMod2": OmenEffect(lord="amanamu_mod"),
    f"{_OMEN}OnAbyssGuarenteeLichTypeMod3": OmenEffect(lord="kurgal_mod"),
    f"{_OMEN}OnAbyssAddPrefixes": OmenEffect(adds="prefix"),
    f"{_OMEN}OnAbyssAddSuffixes": OmenEffect(adds="suffix"),
    f"{_OMEN}OnAbyssVeilAllAndCorrupt": OmenEffect(replaces_all=True),
}
"""What each omen changes, by its id."""


def combined(omens: Collection[str]) -> OmenEffect:
    """What the omens with the ids ``omens`` change together."""
    changes: dict[str, Any] = {}
    for omen in omens:
        changes |= EFFECTS[omen].changes()
    return OmenEffect(**changes)


def exclude_each_other(omen: str, other: str) -> bool:
    """Whether two omens change the same thing, so that only one can apply."""
    return not EFFECTS[omen].changes().keys().isdisjoint(EFFECTS[other].changes())
