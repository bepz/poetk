# Runic Remnant Checker

The Runic Remnant Checker shows what the runeshape combinations of the
Runic Remnant are worth. While the book of runeshape combinations is open,
it shows the price of each combination's reward on a tab at the book's right
edge, beside its row, as [poe.ninja](https://poe.ninja/poe2/economy) prices
it:

```text
Runeshape Combinations
[rune][rune][rune][rune]          1x Swift Alloy |[ 2.5 (divine orb)]
[rune][rune][rune]               1x Orb of Alchemy |[ 1.2 (exalted orb)]
[rune][rune][rune]                  2x Runic Alloy |[ 1 (divine orb)]
```

The highest price that shows is gold, and prices below a quarter of it are
dim, so the combination worth making stands out. The tabs grow and shrink
with the game's interface.

Enable it with its switch in the list of pages in the options. It has no
panel: the prices show over the game, in passive and interactive mode, while
the game has focus.

## How it reads the book

The tool recognises the runes by their pictures, which come from the game's
files, and finds each combination by its runes in their order. It doesn't
read the book's text, so the size of your screen, the language of the game
and its font don't matter.

The game always shows the book at the same place, as large as your screen
is high. Five times a second, the tool looks at the top of the book's
parchment, above its title, to tell whether the book is open. That takes a
fraction of a millisecond, so the prices show about a quarter of a second
after you open the book. While it is open, the tool reads the rows about
three times a second, so the prices follow the list as you scroll it. A row
that the list cuts off at its top or bottom gets its price once you scroll
it into view.

The game has to fill the screen, as it does in fullscreen or in borderless
windowed mode. Keep poetk's panels away from the book: the tool can't see
what a panel covers.

## Prices

- A price is for the whole reward: *2x Runic Alloy* is worth two Runic
  Alloys.
- Prices show in divine orbs from one divine up, else in exalted orbs. The
  tab shows the currency's picture.
- Rewards that aren't one item, like *5x Random Currency*, have no price, nor
  have gems of a set level, like a level 20 *Detonate Living*, which
  aren't traded on the exchange. Neither have items that poe.ninja has no
  price of. Set [custom values](#custom-values) for them.

The prices are of the **League** in poetk's [general
options](../using-poetk.md#options). They load from poe.ninja the first time
the tool sees the book, and again once they are an hour old. poetk shares
them with the other tools, like [Economy](economy.md), so poe.ninja gets no
more requests for them.

## Custom values

On the tool's page in the options, **Custom values** sets what combinations
are worth to you, such as a unique item, which poe.ninja doesn't price. Click
**+** beside the heading, type any part of the combination's name, like
*boots*, and choose it from the list. Then set the value and its currency:
divine, exalted or chaos orbs. You can change a value in the table at any
time, and delete it with its bin.

A custom value shows instead of poe.ninja's price, in the currency you chose,
also for combinations that poe.ninja prices. To tell which price is highest,
the tool counts custom values in divine orbs at poe.ninja's rates.
