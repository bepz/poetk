# poetk

**Path of Exile Toolkit**: an in-game overlay for Path of Exile 2, and a
Python framework for building the tools that run in it.

poetk sits as a transparent overlay above the game window. Tools place small
panels on it to show you information while you play: where you are, what
just happened, whatever a tool decides is useful. poetk reads the game's
client log, so tools can react to area changes, level-ups, chat messages,
and more.

poetk supports **Path of Exile 2 on Windows**.

!!! note "Early development"

    Until version 1.0.0, a new minor version may break the framework API.

## Getting started

Download one of these from the
[latest release](https://github.com/bepz/poetk/releases/latest):

- `poetk-win-Setup.exe` installs poetk for your Windows user, into
  `%LOCALAPPDATA%\poetk`, with a shortcut on the desktop and in the Start
  menu. It needs no admin rights. Uninstall it in Windows' settings, under
  *Apps*.
- `poetk-win-Portable.zip` needs no installation: unzip it anywhere and start
  `poetk.exe`.

Neither needs Python, and both [keep poetk up to date](using-poetk.md#updates).

To run poetk from source instead, for example to write tools, you need
[uv](https://docs.astral.sh/uv/):

```sh
git clone <repository-url>
cd poetk
uv run poetk
```

uv installs the right Python version (3.14) and all dependencies on the first
run. poetk then shows an icon in the system tray, and its overlay appears
whenever the game is in front.

## Where to go next

- [Using poetk](using-poetk.md): the overlay, its modes, the options, and
  what to do when something doesn't work.
- [Menus](menus.md): make menus that open around the mouse, for chat
  commands, texts and your tools' hotkeys.
- [Hotkeys](hotkeys.md): set all hotkeys in one place, and add your own, like
  ++f5++ for `/hideout`.
- [Writing tools](writing-tools.md): build your own tool, step by step along
  the example tool that ships with poetk.
- [Built-in tools](tools/index.md): the tools that come with poetk:
  - [Campaign Guide](tools/campaign-guide.md): follow your own route through
    the campaign, with notes for each zone and level.
  - [Craft assist](tools/craft-assist.md): see the mods of an item, what you
    can use on it, and which mods that can add.
  - [Economy](tools/economy.md): search the prices of currency,
    unique items and more, as poe.ninja collects them.
  - [Notes](tools/notes.md): read your Markdown notes while you play, and
    write them on the overlay.
  - [Runic Remnant Checker](tools/runic-remnant.md): see what the
    runeshape combinations of the Runic Remnant are worth.
  - [Session Stats](tools/session-stats.md): see how long you've played this
    session, your deaths, levels gained and areas entered.
  - [Speedrun Timer](tools/speedrun-timer.md): time your campaign runs, with
    the time spent in each zone, your level-ups and deaths.
  - [Whispers](tools/whispers.md): read your conversations with other players,
    also those from long ago.
- [API reference](reference/index.md): everything the framework offers to
  tools.

---

poetk is free software under the MIT License. This product isn't affiliated
with or endorsed by Grinding Gear Games in any way.
