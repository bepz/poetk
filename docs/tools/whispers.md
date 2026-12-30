# Whispers

Whispers shows what you and other players whispered to each other, as one
conversation per player with its full history.

Enable it with its switch in the list of pages in the options. The panel
shows in interactive mode only.

## Conversations

Each open conversation has a tab, the one with the newest whisper first:

```text
Monday, 28 December 2026
22:14  Exile_One  can you help with the trial?
22:15  You        sure, one minute
                  invite me
Tuesday, 29 December 2026
03:45  Exile_One  thanks!
```

Hold the mouse over a whisper to see its date and time to the second. Select
text with the mouse and press ++ctrl+c++ to copy it.

Items are in brackets: `[Headhunter, Heavy Belt] price?`. This works for items
that somebody linked, and for what the trade site's messages ask for. The log only
has an item's name, so poetk can't show its mods, and it marks a name that
somebody typed the same way. It knows the English names only.

- A whisper that you receive or send opens the player's tab. If it came while
  poetk was closed, the tab opens on the next start.
- The cross closes a tab. It stays closed, also after a restart, until there is
  a new whisper. Then it is back with everything from before.
- The first time that you use the tool, no tabs are open.

The buttons below the conversation are for its player:

| Button                       | What it does                                                    |
| ---------------------------- | --------------------------------------------------------------- |
| **Reply** (arrow)            | Opens the game's chat with the player's name, for you to write. |
| **Invite** (person and plus) | Invites the player to your party, with `/invite`.               |
| **Visit** (house)            | Takes you to the player's hideout, with `/hideout`.             |
| **Copy** (two sheets)        | Copies the player's name.                                       |

The first three switch to passive mode, so that the game gets the keys. poetk
needs the clipboard for them for a moment, and then puts back the text that it
held.

## History

The clock at the top right lists every conversation, also those without a tab.
Each has its newest whisper next to the player's name, below headings for when
that was:

```text
Today
14:32   Exile_One      thanks!
Yesterday  29 December 2026
22:41   MapRunner      You: sure, one minute
Earlier in December
20 Dec  Old_Friend     long time no see
```

Type into the search field to find players and whispers. The whispers that
contain what you typed are listed below their player, the newest first. If only
the name of a player matches, their newest whisper is there instead.

Click a row to open the conversation. If you searched for a whisper, the
conversation opens at that whisper and highlights it. Without open tabs, the
list always shows.

## Where the whispers are

The whispers come from the game's log, `Client.txt`, so those from before you used
poetk are there too. poetk doesn't copy them: if you delete the log, they are gone.

The log only knows the names of characters. Somebody who whispers to you from two
characters has two conversations.

The tool only remembers which tabs are open and which whisper was the newest, in
`%APPDATA%\poetk\tools\whispers\state.json`.
