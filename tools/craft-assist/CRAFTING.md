# How crafting works

What Craft assist needs to know to tell which crafts an item allows and
what they can do to it: how to read the item, which mods can roll, what
each craft does, and where the data for all of this comes from.

The levels, item classes and affix slots below match the game's files, except
that jewels have 2 slots each, which the files don't say. The rest of the rules
aren't checked in the game yet.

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
the base is the longest known base name in it. Its item class has to fit too,
as there is a one-handed and a two-handed Energy Blade.

**Finding the mods:** by kind and name, and by text where several mods share a
name. The desecrated suffixes of a lord share one, such as *of Kurgal*, as do
all bloodforged mods (*of Blood*). Mods of essences are in a list of their
own.

## Which mods can roll

- A mod can roll on a base if its domain is the base's (desecrated and
  bloodforged mods excepted), and the first of its spawn tags that the base
  has gives it a weight above 0.
- A mod group already on the item blocks the other mods of that group.
- Some mods add tags to the item, which are checked like the base's tags. A
  wand with levels for fire spells can't get levels for chaos spells.
- Tiers above the item level can't roll. Desecrated mods ignore the item
  level.

**Affix slots:** magic items have 1 prefix and 1 suffix, rare items 3 each,
jewels 2 each. Flasks, charms and tablets can't become rare. Two mods of liquid
emotions allow a jewel one more prefix or suffix.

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
| Essences and alloys | Lesser to Greater: magic. Perfect, corrupted and alloys: rare | magic: makes it rare with the essence's mod. Rare: replaces a random mod with it |
| Abyssal bones (desecration) | rare, no desecrated mod yet | adds a desecrated mod, removing a random one first on a full item. The bone is by item class: jawbone for weapons and quivers, rib for armour, collarbone for jewellery, cranium for jewels and vertebrae for maps (both Preserved only) |
| Reforging | material by item class | forgemarks replace mods of your choice with random fractured ones, upgrading forgemarks raise a mod's tier, bloodmarks replace a suffix with a bloodforged mod, one per item; marks can't go on fractured items |
| Liquid emotions | rare jewel | removes a random mod, adds a certain one, by the kind of jewel |
| Fluxes | an elemental resistance | changes a random one to another element or to chaos |
| Catalysts | ring, amulet or jewel | adds quality that strengthens the mods with a tag |
| Chance | | which unique it gives can't be known in advance |

**Greater and Perfect currency** only roll mods from a minimum mod level:

| Currency | Greater | Perfect |
| --- | --- | --- |
| Transmutation, Augmentation | 44 | 70 |
| Regal, Exalted, Chaos | 35 | 50 |
| Reforging | 35 | 50 |

Gnawed bones and the lowest forgemarks only work up to item level 64,
upgrading forgemarks up to 35. Ancient bones roll mods from level 40, and
bloodforged mods need item level 65.

Omens change what the next currency does, such as which side an Exalted Orb
adds to. Some combine.

## Chances

A mod family's chance is the spawn weight of its tiers that can roll,
divided by the weight of every family that can roll, prefixes and suffixes
together. For Chaos it's the chance that a mod is removed times the
family's share of the sides with room afterwards. A result built on
unknown weights is incomplete and has to say so.

## Data

All data comes from poe-automine, our own datamining tool. It reads the
installed game's files, and only the weights from poe2db. It writes one JSON
file per topic, each with a JSON Schema:

| File | Used for |
| --- | --- |
| `base_items` | finding the base; its item class, domain and tags |
| `mods` | the mods that can roll, with desecrated, bloodforged and corruption mods |
| `essences` | which mods essences and alloys add to which item class |
| `crafting` | currency and omens, with their levels and item classes; what liquid emotions add, fluxes change and catalysts enhance; affix slots |
| `weights` | chances |
| `translations` | reading items in the game's other languages |
| `stats`, `exchange`, `pictures` | trade ids and pictures, if needed |

Run it after a game patch. poetk is to ship all of the files, and every tool to
use them through poetk's API. Each file has the `version` of the game it was made
from, so Craft assist can say when its data may be out of date.

**The rules are code.** The files only say in words what a currency or an omen
does, such as that a Regal Orb needs a magic item. Craft assist has to know
each currency's `action` and each omen's id.

**Weights are estimates.** The game's files don't have them. They are poe2db's,
measured by players in patch 0.4:

- Only equipment has them. Jewels, flasks, charms, waystones, tablets and coins
  have none, and neither have desecrated and bloodforged mods.
- For some item classes, such as swords, axes, daggers and claws, all of them
  are `borrowed` from other classes. Show chances from these as less certain.
- Some newer mods have none. It's worst for wands and staves, where a quarter of
  the mods is missing.
- They are under CC BY-NC-SA 3.0, not poetk's MIT licence: ship them in
  their own file, with the licence, and name poe2db and Krakenbul.

## Other tools

[LazyPoe2](https://github.com/andyanthoine/LazyPoe2) does much of the same, with
data from RePoE, poe2db and the trade site. Its data is good to check ours
against. Its code is under GPL-3.0, so none of it can go into poetk, which is
under MIT.

## Languages

Craft assist reads English items first. `translations` has what the game's other
languages need later.

## Open questions

- How the game picks between a prefix and a suffix if a liquid emotion can add
  either.
- What to show first: the mods on the item and what can still roll, then
  filtering by currency, then chances.
