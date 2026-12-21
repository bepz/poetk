# Session Stats

Session Stats shows the statistics of your current play session: how long
you've played, how often you died, how many levels you gained, how many
areas you entered, and how long you've been in the current area.

Enable it with its switch in the list of pages in the options.

It's also the example that [Writing tools](../writing-tools.md) walks
through, if you want to see how a tool like it is made.

## The panel

```text
Played: 1:23:45
Deaths: 2
Levels gained: 5
Areas entered: 14
In Clearfell Encampment for 4:05
```

- **Played** counts only while the game has focus, so the time you spend in
  other windows, or with the game closed, doesn't count. Using poetk's
  overlay in interactive mode doesn't take the focus from the game.
- While AFK mode is on, **Played** pauses and says *(paused while AFK)*,
  unless the *Count AFK time* option is on.
- **Deaths** and **Levels gained** count everyone in your area, including
  party members, unless you name your character in the options.
- The time in the current area also counts only while the game has focus.
  It starts with the first area you enter after poetk starts.

## Sessions

The session continues when you close poetk and start it again, until you
start a new one: click **Reset** (the undo arrow) on the panel in interactive
mode, or press the *Reset* hotkey. Session Stats saves the session whenever
it counts something, when the game loses focus, and every minute of play.

The session is kept in `%APPDATA%\poetk\tools\session-stats\state.json`.

## Options

| Option             | Meaning                                                         |
| ------------------ | --------------------------------------------------------------- |
| **Character**      | Only count this character's deaths and level-ups. Empty: everyone's in your area. |
| **Count AFK time** | Keep counting the time played while AFK mode is on.             |

On the [*Hotkeys*](../hotkeys.md) page, under *Session Stats*:

| Hotkey    | Meaning                                    |
| --------- | ------------------------------------------ |
| **Reset** | Starts a new session, even while you play. |
