# Economy

Economy searches the prices of the currency exchange, as
[poe.ninja](https://poe.ninja/poe2/economy) collects them. It covers every
category of poe.ninja's exchange pages: currency, fragments, abyssal bones,
uncut and lineage gems, essences, soul cores, idols, runes, omens,
expedition items, liquid emotions, catalysts, verisium, and forgemarks.
Unique items aren't included.

Enable it with its switch in the list of pages in the options.

## Searching

In interactive mode, type part of an item's name into the search field on
the panel. Economy shows the items whose names contain every word you
typed, best match first:

```text
[Search the exchange: exalted     ]
   Exalted Orb                1 ex    -66%
   Greater Exalted Orb      3.2 ex    +12%
   Perfect Exalted Orb      0.4 div    +5%
Conquerors of Wraeclast on poe.ninja, 14:02.
```

- Prices show in divine orbs from one divine up, and in exalted orbs below
  that, like on poe.ninja.
- The last column is how much the price changed over the last 7 days.
- Hover over a name to see its category and how much of it was traded on
  the last day.
- The item named exactly as you typed comes first, then names that start
  with it, then the others. Among those, items that are traded more come
  first.
- Up to 12 items show. If more match, type more to narrow the search.

The results stay on the panel in passive mode, so you can keep an eye on
prices while you play. The search field shows only in interactive mode.

## Where the prices come from

Economy loads the prices from poe.ninja when it starts, and every 30
minutes after that, as poe.ninja doesn't update them more often. The line
below the results names the league and when the prices were loaded, or
what went wrong. The item pictures are kept in
`%APPDATA%\poetk\tools\economy\cache`, so they load only once.

## Options

| Option     | Meaning                                                                                        |
| ---------- | ---------------------------------------------------------------------------------------------- |
| **League** | The league whose prices to show, by its name on poe.ninja, like *Standard*. Empty: the current challenge league. |

If poe.ninja has no league by that name, the panel lists the leagues it has.
