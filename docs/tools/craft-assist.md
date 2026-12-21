# Craft assist

Craft assist reads the item under the mouse, and shows what you can do with it on a
panel next to the game's inventory or stash, from top to bottom:

1. The item with its mods, the room for more, and the mods that the picked currency can
   remove.
2. The currency that works on it, in tabs. Click one, such as a Chaos Orb.
3. The omens for it. Click those that you want to use, such as the Omen of Whittling.
4. Which mods the item can lose and get then, and how likely each is.

Enable it with its switch in the list of pages in the options, then set its
hotkey on the [*Hotkeys*](../hotkeys.md) page.

## Reading an item

Hold the mouse over an item in the game and press the *Open Craft assist* hotkey. Craft
assist presses the game's own shortcut, ++ctrl+alt+c++, which copies the item with
the details of its mods, and puts back the text that was on the clipboard before.

The panel opens next to the game's inventory if the item is on the right half of the
screen, else next to the stash, and covers the screen's whole height. Nothing else of
poetk shows meanwhile. Click next to the panel to close it, or press the hotkey of
interactive mode. You can resize it with the grip in its menu until poetk quits, and
open the options of Craft assist with the gear there.

If you read the same item again, the panel is as you left it, with the currency that you
picked. Another item, or the same one after it changed, starts without a picked currency.
Without an item under the mouse, the panel doesn't open.

```text
Spirit Fletch
Rare Chieftain Bow, item level 77
Prefixes 1 of 3                                  Level
T2   73(65-74)% increased Physical Damage           70
     +157(150-174) to Accuracy Rating
     Free
     Free
Suffixes 1 of 3                                  Level
T4   10(8-10)% increased Attack Speed       [skull] 11
     Free
     Free

[Standard] [Abyss] [Essences] [Alloys] [Marks] [Other]
[Chaos Orb] [Greater Chaos Orb] [Perfect Chaos Orb] [Exalted Orb] …
```

- The numbers in brackets are the range that the mod can roll. *T1* is a mod's best
  tier. *Level* is the modifier level, which decides what the Omen of Whittling removes.
- Special mods have a color and an icon: orange with a cracked stone if they are
  fractured, green with a skull if desecrated, and blue with a hammer if crafted. Hold
  the mouse over a mod to read this too, and its name.
- *Free* stands for a mod that the item still has room for. This takes into account what
  its base allows, like the *-1 Suffix Modifier allowed* of a Distorted Amulet. An item
  that can't change anymore, for example because it is corrupted, has no free ones.
- Each tab has one kind of currency: standard currency, abyssal bones, essences, alloys,
  and forgemarks and bloodmarks. The last one has the rest: catalysts, liquid emotions,
  fluxes and special Vaal currency. Tabs with nothing for the item are grayed out.
- Hold the mouse over a picture to read what it is, and the game's description. This
  includes the minimum modifier level or the maximum item level of the currency.
  Greater and Perfect currency is marked with *II* and *III*.
- As long as you picked nothing, you see [what can still roll](#what-can-still-roll).

Runes and everything else for sockets aren't in the list. Craft assist doesn't know
how much quality and how many sockets an item has, so it also lists currency for
these on an item that already has the most.

Craft assist reads items in every language of the game, but shows the currency, and the
mods that an item can get, in English. Only English items have been tested. Please
report it if your language doesn't work. If Craft assist doesn't know an item, for example
because a new patch added it, the panel says so, and which version of the game poetk's
data is from. The text of each item that it read
is in `%APPDATA%\poetk\poetk.log`, which helps when you report a problem.

## What a currency can do

Click a currency or an essence to see which mods the item can lose and which it can
get, the likeliest first. Click it again to pick nothing.

The list of the item's mods at the top shows what it can lose. A mod that is certainly
removed is crossed out. If it is up to chance, the column *Lost* replaces the levels and
has the chance of each mod. A dash means that the mod is safe. Each mod is as likely to
be removed as the others, so these chances are exact.

Below the omens is what the item can get, and what else happens to its mods:

```text
Greater Chaos Orb
Omens
[Whittling] [Sinistral Erasure] [Dextral Erasure]
Adds one of                                         Chance
Prefixes                                             50.0%
>  T1–13  +(10-250) to maximum Life                   17.9%
>  T1–7   (1-151) to (3-220) Physical Thorns damage    9.6%
   …
Suffixes                                             50.0%
v  T1–8   +(6-45)% to Fire Resistance                  6.6%
   T1     +(41-45)% to Fire Resistance    Level 82     0.8%
   T2     +(36-40)% to Fire Resistance    Level 71     0.8%
   …
```

The mods are listed like the item's own. A group with prefixes and suffixes shows them
under their own headings, each with how likely it is to be one of them. A mod shows the
numbers that its tiers can roll together, from the worst to the best, and which tiers
those are.

The picked omens stay when you click a better or a worse version of the currency, to
compare them.

Some currency and omens add or remove several mods at once, such as *Adds four of* for
an Orb of Alchemy. Each chance is then the one that a mod is among them.
Click a mod to see its tiers that the item can get, with their modifier levels, and
click it again to hide them. Only those show that the item's level allows, and for
Greater and Perfect currency only those that are good enough.

This works for:

- Orbs of Transmutation, Augmentation, Alchemy and Annulment, and Regal, Exalted and
  Chaos Orbs
- Essences and alloys. Those that replace a mod only remove one if the new mod fits
  afterwards: if all suffixes are taken, an essence that adds a suffix removes a suffix.
  This is an assumption, and the panel says so where it matters.

- Liquid emotions, which replace a mod of a jewel by one of the same kind
- Fluxes, which turn one resistance into another
- Abyssal bones: the mods that you can be offered at the Well of Souls, of which some
  only come from bones
- Forgemarks, upgrading marks and bloodmarks. Choose the mod that the mark goes on in
  the list above the results. This assumes that a forgemark replaces a prefix by a
  prefix and a suffix by a suffix, which nobody has confirmed.
- Fracturing Orbs, which lock one of the mods
- Divine Orbs: the mods whose numbers change
- Catalysts: the mods that their quality strengthens
- Vaal Orbs: the enchantments that the item can get. Other results are possible too.
- Orbs of Sacrifice and Vaal Siphoners, which remove a mod of a corrupted item

For everything else, the panel shows what the game says about it.

The omens are those that work on this item and change which mods it loses or gets. Hold
the mouse over one to read the game's description. You can pick several. Those that don't
work together with a picked one are grayed out, such as the one for only suffixes after
you picked the one for only prefixes. Click the picked one again to free them. Some omens,
like the *Homogenising* ones, are left over from earlier leagues. They only show if the
**League** in poetk's [general options](../using-poetk.md#options) is a permanent one,
like *Standard*.

The game doesn't tell how likely its mods are. The chances are estimates, based on
what Krakenbul and the Prohibited Library Discord measured in patch 0.4, as
[poe2db](https://poe2db.tw) lists it. Hold the mouse over a chance to read this too:

- Some kinds of items, such as swords and axes, have the numbers of similar ones.
- A **?** stands for a mod that nobody has measured, often a newer one. The chances of
  the others are then a bit too high.
- Nobody has measured jewels, flasks, charms, waystones, tablets and coins. Their mods
  show without chances.

## What can still roll

As long as you picked no currency, you see every prefix and suffix that goes together
with the mods on the item, also if it has no room for more right now. Each chance is the
one among all prefixes, or among all suffixes. Click a mod to see its tiers for the
item's level.

## Hotkeys

On the [*Hotkeys*](../hotkeys.md) page, under *Craft assist*:

| Hotkey        | Meaning                                                          |
| ------------- | ---------------------------------------------------------------- |
| **Open Craft assist** | The hotkey that reads the item under the mouse and opens the panel for it. It can't be ++ctrl+alt+c++ itself. |
