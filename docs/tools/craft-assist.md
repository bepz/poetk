# Craft assist

Craft assist reads the item under the mouse. Its panel shows the item's mods, the
room for more, and everything that you can use on the item. What each craft can do
to the item, with the chances, isn't in it yet.

Enable it with its switch in the list of pages in the options, then set its
hotkey under *Hotkeys* on its page.

## Reading an item

Hold the mouse over an item in the game and press the *Read item* hotkey. Craft
assist presses the game's own shortcut, ++ctrl+alt+c++, which copies the item with
the details of its mods, and puts back the text that was on the clipboard before.

```text
Spirit Fletch
Rare Chieftain Bow, item level 77
Prefix T2             73(65-74)% increased Physical Damage
                      +157(150-174) to Accuracy Rating
Desecrated suffix T4  10(8-10)% increased Attack Speed
Room for a prefix and a suffix.

Currency (23)
   Exalted Orb
   Chaos Orb
Essences and alloys (12)
   …
```

- The numbers in brackets are the range that the mod can roll. *T1* is a mod's best
  tier.
- The room for more mods takes into account what the item's base allows, like the
  *-1 Suffix Modifier allowed* of a Distorted Amulet.
- Expand a currency or an essence to see the omens that change what it does and that
  work on this item.
- Hold the mouse over a row to read the game's description.

Runes and everything else for sockets aren't in the list. Craft assist doesn't know
how much quality and how many sockets an item has, so it also lists currency for
these on an item that already has the most.

The game has to be in English. If Craft assist doesn't know an item, for example
because a new patch added it, the panel says so. The text of each item that it read
is in `%APPDATA%\poetk\poetk.log`, which helps when you report a problem.

## Options

| Option        | Meaning                                                          |
| ------------- | ---------------------------------------------------------------- |
| **Read item** | The hotkey that reads the item under the mouse. It can't be ++ctrl+alt+c++ itself. |
