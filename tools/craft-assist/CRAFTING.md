# How crafting works

What Craft assist needs to know to tell which crafts an item allows and
what they can do to it: how to read the item, which mods can roll, what
each craft does, and where the data for all of this comes from.

The levels, item classes and affix slots below match the game's files, except
that jewels have 2 slots each, which the files don't say. Where the other
rules come from is under [Data](#data).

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
`{ Prefix Modifier "Name" (Tier: N) — tags }`, with *Desecrated*, *Crafted* or
*Fractured* in front where it applies. The simple copy (Ctrl+C) has
neither. A poetk hotkey can send Ctrl+Alt+C and read the clipboard, so one
key press is one action in the game.

**Finding the base:** a magic item's name has its affixes' names around the
base's, and the headers say which these are. A better base can have a word in
front, such as *Exceptional*. The rest has to be the base's name exactly: many are
part of another, like *Ring*. Its item class has to fit too, as there is a
one-handed and a two-handed Energy Blade.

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
jewels 2 each. Flasks, charms and coins can't become rare. Two mods of liquid emotions
allow a jewel one more prefix or suffix. The implicit mods of some amulets and rings
change both numbers: a Distorted Amulet can have 1 suffix less, a Dusk Ring 1 prefix
more and 1 suffix less.

**Tablets** need a passive skill of the Atlas before Alchemy, Regal, Exalted
and Chaos Orbs work on them.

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
| Divine | magic, rare or unique | rerolls values within their tiers, not those of fractured mods |
| Fracturing | rare, not fractured, 4 or more mods that can fracture | fractures a random mod, each 1 in N; desecrated mods can't |
| Vaal | | corrupts it: enchantments from the base's corruption pool |
| Essences and alloys | Lesser to Greater: magic. Perfect, corrupted and alloys: rare | magic: makes it rare with the essence's mod. Rare: replaces a random mod with it |
| Abyssal bones (desecration) | rare, no desecrated mod yet | adds a desecrated mod, removing a random one first on a full item. The player chooses it from three at the Well of Souls. The bone is by item class: jawbone for weapons and quivers, rib for armour, collarbone for jewellery, cranium for jewels and vertebrae for maps (both Preserved only) |
| Reforging | material by item class | forgemarks replace mods of your choice with random fractured ones, upgrading forgemarks raise a mod's tier, bloodmarks replace a suffix with a bloodforged mod, one per item; marks can't go on fractured items. Jewels must be rare |
| Liquid emotions | rare jewel with a mod of the kind that is added | replaces a prefix by a certain crafted prefix, or a suffix by a suffix, by the kind of jewel |
| Fluxes | magic or rare, with an elemental resistance | changes a random one to another element or to chaos |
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

An item can only have one crafted mod and one desecrated mod. The rune *Astrid's
Creativity* allows a second crafted mod. An item with as many as it can have
refuses essences, alloys and liquid emotions. Fractured mods can't be removed
or changed, and desecrated ones can't be fractured, but a forgemark can replace
them.

Omens change what the next currency does, such as which side an Exalted Orb
adds to. Some combine. Eight of them, such as the Homogenising ones, are left over
from earlier leagues: the game's exchange only has them in Standard, so Craft assist
only shows them in permanent leagues (`game_data.is_standard_only`).

## Chances

A mod family's chance is the spawn weight of its tiers that can roll,
divided by the weight of every family that can roll, prefixes and suffixes
together. For Chaos it's the chance that a mod is removed times the
family's share of the sides with room afterwards.

Where an item gets several mods, such as from an Orb of Alchemy, each one changes which
can come after it: it takes a slot, blocks its groups, and can rule out others by its
tags. The chance that a family is among them is the sum over every order in which the
mods can come.

A Potent Liquid Contempt or Ferocity can add either a prefix or a suffix. The new
mod goes where the removed one was, so the chance of the prefix is the share of
prefixes among the mods that can be removed. "+1 Suffix Modifier allowed" is
always a prefix, and "+1 Prefix Modifier allowed" always a suffix. All other
emotions only add one kind to each jewel.

A result built on unknown weights is incomplete and has to say so.

## Data

All data comes from poe-automine, our own datamining tool. It reads the
installed game's files, and only the weights from poe2db. It writes one JSON
file per topic, each with a JSON Schema:

| File | Used for |
| --- | --- |
| `base_items` | finding the base; its item class, domain, tags and the skills it grants |
| `mods` | the mods that can roll, with desecrated, bloodforged and corruption mods |
| `essences` | which mods essences and alloys add to which item class |
| `augments` | what runes and soul cores do on which item class |
| `crafting` | currency and omens, with the game's texts, their levels and item classes; what liquid emotions add, fluxes change and catalysts enhance; affix slots |
| `weights` | chances |
| `translations` | reading items in the game's other languages |
| `stats`, `exchange`, `pictures` | trade ids and pictures, if needed |

poetk ships all of the files, and Craft assist uses them through
`poetk.game_data`. `game_data.version()` is the version of the game that they are
from, so Craft assist can say when they may be out of date.

**The rules are code.** The files only say in words what a currency or an omen
needs, such as that a Regal Orb needs a magic item. `game_data.obstacle` knows
this for each currency's `action` and each omen's id, and says why something
can't be used on an item. `game_data.rollable_mods` has the mods that can roll.

The game's `description` of a currency often leaves open what it is for. Its
`directions` usually say it, such as "left click a rare item to apply it". Where
both leave room, the rules follow other sources:

| Rule | Source |
| --- | --- |
| Forgemarks and bloodmarks also work on magic items, except for jewels | directions; confirmed by a player |
| Forgemarks can replace a desecrated mod | confirmed by a player |
| Liquid emotions need a mod to replace of the kind that they add | tried in the game with a Liquid Paranoia, which adds a suffix: it replaced the suffix of a jewel, but not on one with only prefixes: "Item does not meet the required number of mods" |
| An essence that replaces a mod only removes one if its own mod fits afterwards | assumed, as the item would have too many mods otherwise |
| The Essence of the Breach also works on fractured items, which then have two fractured mods | tried in the game on a rare ring with a fractured prefix |
| Homogenising omens add a mod that has a tag in common with one on the item, such as *fire* | assumed: the game only says "of the same type as an existing Modifier" |
| The Alchemy omens give the most prefixes or suffixes that the base allows, and the rest of the 4 mods on the other side | the omens' descriptions; the 4 mods are from the orb's |
| Omens that change different things work together, such as Whittling and Sinistral Erasure | assumed |
| Divine Orbs don't change fractured mods | guides say that nothing but reforging can change them |
| Divine Orbs also reroll implicit mods | the Omen of the Blessed makes them reroll *only* these |
| Fluxes also work if the item has the resistance that they change to | assumed |
| Abyssal bones also offer ordinary mods, with at least the bone's lowest level | desecrated mods like *of Ease* on players' items |
| An omen for only prefixes or suffixes removes a mod of that kind if there is no room for another | assumed |
| The Omen of Putrefaction keeps fractured mods | assumed |
| A forgemark's new mod is of the same kind as the one it replaces | assumed |
| An upgrading mark raises a mod by exactly one tier, and the player chooses the mods for all marks | guides |
| A second crafted mod is refused | confirmed by a player; the game says that an item can only have one, and one more with *Astrid's Creativity* |
| Mirrors work on "an equipable non-unique item", so not on waystones | directions |
| Baubles work on "a flask", not on charms | directions; confirmed by a player |
| Perfect Fluxes work on every base that grants a skill, also some amulets and traps, and on unique items, whose skills we don't know | the game's table of skills that items grant |
| Orbs of Extraction also work on corrupted items | [a guide](https://www.vhpg.com/poe-2-orb-of-extraction/); the game says that temple currency is typically for these |
| Coins are magic, never rare, and drop corrupted | [a guide](https://games.gg/path-of-exile-2/guides/path-of-exile-2-prosperos-coins-how-to-get-and-use/) and LazyPoe2's sample item |
| Only a Scroll of Wisdom works on unidentified items | the game's error "Target is not identified."; [the first game](https://www.poewiki.net/wiki/Identify) works like this |

The rules don't know an item's quality and sockets, nor which unique items are
Vaal ones, the only corrupted ones that a Vaal Cultivation Orb works on.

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

`translations` has the words that the game writes around an item, and the names and
texts of bases and mods, in each of its languages. The first line, *Item Class:*,
tells which one it is. Craft assist reads all of them in the same way:

- A mod is found by its name, its words with a `#` for each number, and its numbers.
- The base is the longest known name in the item's name. English is stricter, see
  [Reading the item](#reading-the-item): the words for better bases, such as
  *Exceptional*, aren't in the data for other languages. So a base that is newer than
  the data can be taken for another one there.
- Some translations give the same name to a few different bases. The first counts.

This was only tried with English items from the game. Those in other languages were put
together from the data, so it isn't certain that the game writes them like this.

## What it shows

From top to bottom: the item's mods, the currency that works on the item, in tabs,
the omens for the picked one, and what it can do then, with the chances. Without a pick,
it shows what can still roll. The pick and its omens stay when the item is read again.
