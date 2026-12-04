# poetk-session-stats

The example tool of [poetk](../../README.md): Session Stats. It shows how
long you've played, how often you died, how many levels you gained, how many
areas you entered, and how long you've been in the current one. Time counts
only while the game has focus. The session continues after a restart of
poetk, until you reset it with the button in interactive mode or a hotkey of
your choice.

Its options:

- **Character:** only count this character's deaths and level-ups, not
  those of party members.
- **Count AFK time:** keep counting the time played while AFK mode is on.
- **Reset:** a hotkey that starts a new session, even while you play.

It's the reference for tool developers: the
[tool guide](../../docs/writing-tools.md) walks through its code step by
step. It uses options, game events, the game's focus, a state file, a
hotkey, and a button for interactive mode.
