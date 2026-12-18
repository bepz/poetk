# How crafting works

What Craft assist needs to know to tell which crafts an item allows and
what they can do to it: how to read the item, which mods can roll, what
each craft does, and where the data for all of this comes from.

The numbers below aren't checked in the game yet.

## Reading the item

The game copies a hovered item to the clipboard as text, in the game's
language. Sections are separated by `--------`. The parts that matter for
crafting:

- `Item Class:`, `Rarity:`, the name and the base type
- `Item Level:`
- `Corrupted`, `Sanctified`, `Mirrored`, `Unidentified`
- the mods

**Mods need the advanced copy (Ctrl+Alt+C).** Only it names each mod's
kind and tier, in headers like
`{ Prefix Modifier "Name" (Tier: N) — tags }`, with *Desecrated* or
*Fractured* in front where it applies. The simple copy (Ctrl+C) has
neither. A poetk hotkey can send Ctrl+Alt+C and read the clipboard, so one
key press is one action in the game.

**Finding the base:** a magic item's name contains its affixes' names, so
the base is the longest known base name in it. The item's mods are matched
to the mod data by name and kind.

## Which mods can roll

- A mod can roll on a base if its domain is the base's (desecrated and
  bloodforged mods excepted), and the first of its spawn tags that the base
  has gives it a weight above 0.
- A mod group already on the item blocks the other mods of that group.
- Tiers above the item level can't roll. Desecrated mods ignore the item
  level.

**Affix slots:** magic items have 1 prefix and 1 suffix, rare items 3 each,
jewels 2 each. Flasks, charms and tablets can't become rare.

## What each craft does

Corrupted, sanctified and mirrored items can't be changed at all.

| Currency | Needs | Does |
| --- | --- | --- |
| Transmutation | normal | adds a prefix or a suffix (makes it magic) |
| Augmentation | magic, a side with no mod | adds a mod on that side |
| Alchemy | normal or magic, a base that can be rare | removes all mods, makes it rare with 4 |
| Regal | magic | makes it rare, adds a mod |
| Exalted | rare, room on a side | adds a mod; omens can rule out a side |
| Chaos | rare | removes a random mod that isn't fractured, adds one |
| Annulment | magic or rare | removes a random mod; the Light omen only desecrated ones |
| Divine | magic or rare with mods | rerolls values within their tiers |
| Fracturing | rare, not fractured, 4 or more mods that can fracture | fractures a random mod, each 1 in N; desecrated mods can't |
| Vaal | | corrupts it: enchantments from the base's corruption pool |
| Essences | Lesser to Greater: magic. Perfect and corrupted: rare | magic: makes it rare with the essence's mod. Rare: replaces a random mod with it |
| Abyssal bones (desecration) | rare, no desecrated mod yet | adds a desecrated mod, removing a random one first on a full item. The bone is by item class: jawbone for weapons and quivers, rib for armour, collarbone for jewellery, cranium for jewels and vertebrae for maps (both Preserved only) |
| Reforging | material by slot | bloodmarks replace a suffix with a bloodforged mod, one per item; marks can't go on fractured items |
| Chance | | which unique it gives can't be known in advance |

**Greater and Perfect currency** only roll mods from a minimum mod level:

| Currency | Greater | Perfect |
| --- | --- | --- |
| Transmutation, Augmentation | 44 | 70 |
| Regal, Exalted, Chaos | 35 | 50 |
| Reforging | 35 | 50 |

Gnawed bones only work up to item level 64; Ancient bones roll mods from
level 40.

## Chances

A mod family's chance is the spawn weight of its tiers that can roll,
divided by the weight of every family that can roll, prefixes and suffixes
together. For Chaos it's the chance that a mod is removed times the
family's share of the sides with room afterwards. A result built on
unknown weights is incomplete and has to say so.

## Data

| Data | Source |
| --- | --- |
| Mods, bases, mod groups, spawn tags, corruption enchantments | [RePoE for PoE 2](https://repoe-fork.github.io/poe2), extracted from the game files |
| Spawn weights | [poe2db](https://poe2db.tw/us/): its mod index and one page per item class. RePoE only has 0 or 1 |
| Essences: which mod on which item class | [poe2db](https://poe2db.tw/us/Essence) |
| Trade ids, if needed | the official trade site's `/api/trade2/data/` |

The data changes with game patches, not while playing. So a script can
build one data file from these sources when a patch comes out, and poetk
ships it or downloads it. poetk itself never asks poe2db.

## Open questions

- The licence of RePoE's data, and whether poe2db may be read by a script,
  and how often.
- Where the data file lives: shipped with poetk, downloaded, or both.
- Languages other than English: the item copy is in the game's language,
  and the mod data's texts are English.
- What to show first: the mods on the item and what can still roll, then
  filtering by currency, then chances.
