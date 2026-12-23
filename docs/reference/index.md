# API reference

This reference is generated from the docstrings of the framework. Tools
import the names they need from the `poetk` package, and their tests also
use `poetk.testing`:

```python
from poetk import AreaEntered, Tool, theme
from poetk.testing import ToolTester
```

The pages below group the names by topic and show the modules they come
from, but those modules are internal: import from `poetk`, so the modules
can change without breaking your tool. The pages show only what `poetk`
exports.

| Page                              | Contents                                                        |
| --------------------------------- | --------------------------------------------------------------- |
| [Tools](tool.md)                  | `Tool`, the base class of every tool, and its `ToolContext`.    |
| [Panels](panel.md)                | `Panel`, where a tool shows its widgets.                        |
| [Radial menus](radial_menu.md)    | A ring of items around the mouse that the player picks from.    |
| [Overlay](overlay.md)             | The overlay's modes.                                            |
| [Client log](client-log.md)       | The events poetk reads from the game's client log.              |
| [Configuration](config.md)        | How options are stored, and the model of a tool without any.    |
| [Options](options.md)             | What an empty option stands for, shown in its field.            |
| [Hotkeys](hotkeys.md)             | Shortcuts for global hotkeys, and the `Hotkey` option type.     |
| [Actions](actions.md)             | What the hotkeys of tools do, for other tools to offer.         |
| [Keyboard](keyboard.md)           | Pressing keys for the player, so that the game does something.  |
| [Zones](zones.md)                 | The campaign's zones by act, and a picker to choose one.        |
| [Leagues](leagues.md)             | The leagues of Path of Exile 2, and a picker to choose one.     |
| [Game data](game-data.md)         | Items, mods and currency, and what can be used on what.         |
| [Prices](prices.md)               | What items are worth on poe.ninja's exchange, shared by tools.  |
| [Widgets](widgets.md)             | Widgets for tools' panels: Markdown text, lists with headers.   |
| [State](state.md)                 | State a tool keeps between sessions.                            |
| [Timers](timer.md)                | Calling the tool back after a while, once or repeatedly.        |
| [File watchers](file-watcher.md)  | Following changes of files and folders, also outside poetk.     |
| [Theme](theme.md)                 | The overlay's colors and text styles, for matching widgets.     |
| [Testing](testing.md)             | Running a tool in tests, like poetk does.                       |
