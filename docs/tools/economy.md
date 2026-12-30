# Economy

Economy searches the prices of items, as
[poe.ninja](https://poe.ninja/poe2/economy) collects them. It covers:

- what trades on the currency exchange: currency, fragments, abyssal bones,
  uncut and lineage gems, essences, soul cores, idols, runes, omens,
  expedition items, liquid emotions, catalysts, verisium, and forgemarks.
- what players list in their stashes: unique weapons, armours, accessories,
  flasks, charms, jewels, relics and tablets, and precursor tablets.

Enable it with its switch in the list of pages in the options.

## Searching

In interactive mode, type part of an item's name into the search field on
the panel. Economy shows the items whose names contain every word you
typed, best match first, in a list with a row per item:

```text
Economy (Conquerors of Wraeclast)
[Search items: exalted                    ]
    Item                    Price   7 days
 ☆  Exalted Orb        0.0092 div     -71%  ⟍
 ★  Greater Exalted Orb    11.92 ex     +39%  ⟋
 ☆  Perfect Exalted Orb    55.56 ex     +91%  ⟋
Fetched from poe.ninja at 14:02.
```

- Prices show in divine orbs from one divine up, and in exalted orbs below
  that. An item isn't priced in itself: a divine orb shows in exalted orbs,
  an exalted orb in divine orbs. To see prices in other currencies, or in
  several, choose them under **Prices in** in the options. Each currency
  then gets a line of its own:

  ```text
   ☆  Divine Orb             109 ex     +33%  ⟋
                          21.6 chaos
  ```
- *7 days* is how much the price changed over the last 7 days. The graph
  after it shows the change day by day, green if the price rose and red
  if it fell, like on poe.ninja. Early in a league, it shows only the days
  with prices.
- Hover over a name to see its category, and how much of it was traded
  lately or, for unique items and tablets, how many are listed. A plus, like
  *10,000+*, means that there are more than poe.ninja could count. A price
  with few listings says little.
- Precursor tablets have a price for each rarity, like *Ritual Tablet
  (Rare)*. Unique items that share a name show their base, like *Waistgate
  (Heavy Belt)*. The price of a unique item doesn't tell what its rolls are
  worth.
- The item named exactly as you typed comes first, then names that start
  with it, then the others. Among those, items that are traded or
  listed more come first.
- Click *Item*, *Price* or *7 days* above the list to sort by it, and again to
  turn the order around. A third click goes back to the best match first. This
  sorts your favorites too, until you restart poetk.
- The list shows up to 12 items and scrolls to the others. Make the panel
  larger to see more at once.
- Up to 50 items show. If more match, type more to narrow the search.

As in the game's search, each word is a
[regular expression](https://regexr.com/), and case doesn't matter:

- `aug|trans` finds names with *aug* or *trans*: both orbs.
- `^exalted` finds names that start with *exalted*.
- `shard$` finds names that end with *shard*.
- `orb !exalted` finds names with *orb*, but not *exalted*.
- `"exalted orb"` finds names with *exalted orb*, space included.

A word that isn't a valid expression, like `orb(`, is searched as it is.
Hover over the search field to see this in short.

## Favorites

Click the star in front of an item to make it a favorite, and again to
remove it. While the search field is empty, the list shows your favorites,
in the order you chose them, so the prices you check often are one look
away.

The favorites also show while you play: in passive mode, the panel shows
them without the search field and the stars, and clears the search. Without
favorites, the panel shows only in interactive mode. To keep it that way
with favorites too, turn off **Favorites while playing** in the options.
Economy remembers your favorites for the next start.

## Where the prices come from

Economy loads the prices from poe.ninja's
[public API](https://poe.ninja/docs/api) when you first search, or right
away if you have favorites that show, one category after the other. After
that, it loads them again only once they are an hour old, as poe.ninja
doesn't update them more often: when you search, or by itself while
favorites show. If loading failed, it tries again after a minute. This keeps
the requests to poe.ninja, a community resource, to what you actually use.
poetk shares the prices with the other tools that show them, like the
[Runic Remnant Checker](runic-remnant.md), so they need no requests of
their own.

The panel's title names the league of the prices, and the line below the
results says when they were fetched, or what went wrong. poetk's log,
`%APPDATA%\poetk\poetk.log`, has an entry for each load, with the number
of requests it took, and a warning for what failed. poetk
comes with the pictures of unique items and tablets. The others load once, and are
kept in `%APPDATA%\poetk\tools\economy\cache`.

## Options

| Option     | Meaning                                                                                           |
| ---------- | ------------------------------------------------------------------------------------------------- |
| **Prices in** | The currencies to show prices in: *Adaptive*, *Divine*, *Exalted* and *Chaos*, as many as you like. *Adaptive*, the default, is divine orbs from one divine up, else exalted orbs. |
| **Favorites while playing** | Show the prices of your favorites in passive mode. Off: the panel shows in interactive mode only. On by default. |

The prices are of the **League** in poetk's [general
options](../using-poetk.md#options). If that league ended, poe.ninja may have
no prices of it, and the panel says so.
