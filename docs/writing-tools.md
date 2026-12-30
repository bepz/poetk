# Writing tools

A tool is a Python package with a `Tool` subclass. poetk takes care of the
overlay, the options, and saving settings, so a tool only describes what it
shows, which options it has, and which game events it reacts to.

This guide walks through the example tool that ships with poetk, in
`tools/session-stats`: Session Stats, which shows how long you've played, how often
you died, how many levels you gained, how many areas you entered, and how long
you've been in the current one. Time counts only while the game has focus.
The session continues after a restart of poetk, until you reset it with a
button:

```python
--8<-- "tools/session-stats/src/poetk_session_stats/__init__.py"
```

## 1. Create the package

poetk isn't published on PyPI yet, so for now tools live in the poetk
repository as packages of its [uv workspace][workspace], one folder per tool:

```text
tools/session-stats/
  pyproject.toml
  src/poetk_session_stats/__init__.py
  tests/test_tool.py
```

The package depends on `poetk` and on Pydantic, which defines the tool's
options. Add it to the root project's `dev` dependency group, so that
`uv sync` installs it next to poetk.

[workspace]: https://docs.astral.sh/uv/concepts/projects/workspaces/

## 2. Describe the options

A tool's options are a [Pydantic](https://docs.pydantic.dev/) model. poetk
builds the tool's tab in the options from it, validates what the user enters,
and saves the values in `config.json`:

```python
class SessionStatsConfig(BaseModel):
    """Options of the Session Stats tool."""

    character: Annotated[str | None, Placeholder("Every character")] = Field(
        default=None,
        title="Character",
        description="Only count this character's deaths and level-ups. "
        "Leave empty to count everyone's in your area, like party members'.",
    )
    count_afk_time: bool = Field(
        default=False,
        title="Count AFK time",
        description="Keep counting the time played while AFK mode is on.",
    )
```

- `title` is the label in the options, and `description` its tooltip.
- Every field needs a default, so the tool works before the user changes
  anything.
- Validation rules are enforced, like a `Hotkey` that must be a shortcut, or
  `min_length`, `ge`, and `le` on a `Field`. For numbers, `ge` and `le` also
  limit the input field.

If saved values break these rules, for example after the user edited
`config.json` by hand or a new version of the tool tightened a rule, poetk
doesn't start the tool. The tool's page in the options shows what is
invalid and lets the user keep the valid values or reset the tool's options.

The options show these field types as editors:

| Type                       | Editor                    |
| -------------------------- | ------------------------- |
| `bool`                     | Checkbox                  |
| `int`, `float`             | Number field              |
| `str`                      | Text field                |
| `Path`                     | Text field with *Browse…* |
| `Enum`                     | Drop-down list            |
| `set` of an `Enum`         | A checkbox per member     |
| `ZoneId`                   | Zones by name, grouped by act, with their area levels |
| `LeagueId`                 | Leagues by name           |
| `Hotkey`                   | Records the keys the user presses |

Fields can also be optional, like `str | None`: an empty text field then
means `None`, a `ZoneId | None` offers *None* as a choice, a
`LeagueId | None` is `None` for the league marked *(current)*, and a `Hotkey | None` can be
cleared. A `Hotkey` with a default shows an arrow that sets it back, once the user changed
it. Fields of other types are shown read-only.

An empty text or path field shows in gray what it stands for. For a field
with a default, that's the default, and leaving the field empty keeps it.
For an optional field, say what empty means with a `Placeholder`, either as
text or as a path in the tool's data folder, which the options show in full:

```python
from typing import Annotated

from poetk import Placeholder


class NotesConfig(BaseModel):
    notes_folder: Annotated[Path | None, Placeholder(in_data_dir="notes")] = None
    character: Annotated[str | None, Placeholder("Every character")] = None
```

Hotkeys are listed on the *Hotkeys* page of the options, under the tool's
name, and its page links to them. To list other options together under a
heading of their own, give each a `Group`:

```python
from poetk import Group


class TimerConfig(BaseModel):
    show_splits: Annotated[bool, Group("Splits")] = True
    split_count: Annotated[int, Group("Splits")] = 10
```

Groups come after the options without one, in the order of their first
option.

A `PercentSlider` shows a number from 0 to 1 as a slider in percent. Give it
the same bounds as the field:

```python
from poetk import PercentSlider


class MapConfig(BaseModel):
    opacity: Annotated[float, Field(ge=0.2, le=1), PercentSlider(0.2, 1)] = 0.6
```

A `ZoneId` is the area id of a zone, such as `G1_1`, which the user picks by
the zone's name:

```python
from poetk import ZoneId


class TimerConfig(BaseModel):
    start_zone: ZoneId = "G1_1"
```

The user chooses the league they play in once, in poetk's general options, and
[`self.context.league`](#the-league) has it, so a tool needs no option for it.
`LeagueId` is for options that mean another league, such as one to compare with.

For a type that the options don't know, give the field an editor of your
own: an `OptionEditor`, whose `create` returns an `Editor`, a widget with a
function that reads the value the user set. The options call that function
when the user applies them, and validate what it returns like the rest:

```python
from poetk import Editor, OptionEditor


class TagsEditor(OptionEditor):
    def create(self, current, optional, context):
        field = QLineEdit(", ".join(current))
        return Editor(field, lambda: [tag for tag in field.text().split(", ") if tag])


class LootConfig(BaseModel):
    tags: Annotated[list[str], TagsEditor()] = []
```

An editor for a list, like a table of entries, can be a section of its own:
with `section = True`, the option's title is a heading, like a group's, with
an info icon beside it that shows its description, and the editor takes the
whole width. Buttons in the editor's `buttons` show at the right of the
heading, such as one that adds an entry. Sections come after the groups.

```python
class BookmarksEditor(OptionEditor):
    section = True

    def create(self, current, optional, context):
        table = BookmarksTable(current)
        return Editor(table, lambda: table.values, buttons=[table.add_button])
```

Options are optional: a tool that needs none skips this step.

## 3. Write the tool

The tool subclasses `Tool` and sets `name`, which is shown as the title of
its panel and its tab in the options. A tool with options also passes its
model as type parameter and sets it as `config_model`:

```python
class SessionStatsTool(Tool[SessionStatsConfig]):
    """Counts the time played, deaths, level-ups and areas of the session."""

    name = "Session Stats"
    config_model = SessionStatsConfig
```

A tool without options leaves both out:

```python
class ClockTool(Tool):
    name = "Clock"
```

Its page in the options only says that it has no options, and has the box to
enable or disable it, like every tool.

`icon` shows before the tool's name in the options. An SVG icon shows in the
theme's accent:

```python
class ClockTool(Tool):
    name = "Clock"
    icon = Path(__file__).with_name("icons") / "clock.svg"
```

poetk calls `start` when the tool is enabled, and `stop` when it's disabled
or poetk closes. Everything the tool may use comes through `self.context`,
a `ToolContext`:

| `self.context.…`         | Use it to…                                                         |
| ------------------------ | ------------------------------------------------------------------ |
| `panel`                  | Show widgets on the tool's overlay panel, which is created on first use. |
| `add_panel`              | Add more panels, also ones that only open on demand.               |
| `config`                 | Read the current option values.                                    |
| `subscribe`              | React to events from the game's client log.                        |
| `read_past_events`       | Read what the game's client log already has, from earlier sessions too. |
| `on_config_changed`      | React when the user changes the tool's options.                    |
| `mode`                   | Check whether the overlay is in passive or interactive mode.       |
| `on_mode_changed`        | React when the overlay switches between passive and interactive mode. |
| `game_focused`           | Check whether the game has focus, without waiting for the client log. |
| `on_game_focus_changed`  | React right away when the game gains or loses focus.               |
| `league`                 | Know which league the user plays in.                               |
| `on_league_changed`      | React when the user chooses another league in poetk's options.     |
| `prices`                 | Know what items are worth on poe.ninja, in that league.            |
| `on_prices_changed`      | React when the prices load, or are gone for another league.        |
| `state_file`             | Keep state that isn't an option, like progress, between sessions.  |
| `data_dir`               | Keep the tool's own files.                                         |
| `add_hotkey`             | React to a keyboard shortcut, even while the game has focus.       |
| `add_action`             | Let other tools offer what a hotkey does, also without a key.      |
| `actions`                | Find what the hotkeys of all running tools do, and run it.         |
| `on_actions_changed`     | React when tools with actions start or stop.                       |
| `add_layer`              | Draw over the whole screen, below the panels.                      |
| `write_to_chat`          | Send a command or message in the game's chat, or start one.        |
| `grab_screen`            | Read what the screen shows, like the game's interface.             |
| `add_timer`              | Do something after a while, once or repeatedly, like a clock.      |
| `add_file_watcher`       | React when files or folders change, also outside poetk.            |

The example tool loads the saved session, adds a label per statistic and a
reset button to its panel, subscribes to the game's events and the options,
and starts a clock that counts the seconds played:

```python
    def start(self) -> None:
        """Continue the saved session, and count what happens in the game."""
        self._session_file = self.context.state_file(Session)
        self.session = self._session_file.load()
        self._afk = False
        self._area: str | None = None
        self._seconds_in_area = 0

        panel = self.context.panel
        panel.icon = ICONS / "session-stats.svg"
        self._played = panel.add_label()
        self._deaths = panel.add_label()
        self._levels = panel.add_label()
        self._areas = panel.add_label()
        self._current_area = panel.add_label()
        self.reset_button = icon_button(ICONS / "reset.svg", "Start a new session")
        self.reset_button.clicked.connect(self.reset)
        panel.add_widget(self.reset_button)
        panel.set_interactive_only(self.reset_button)

        self.context.subscribe(AreaEntered, self._enter_area)
        self.context.subscribe(LevelUp, self._level_up)
        self.context.subscribe(CharacterSlain, self._die)
        self.context.subscribe(AfkModeChanged, self._set_afk)
        self.context.on_config_changed(self._apply_config)
        self.context.on_game_focus_changed(self._follow_focus)

        self.context.add_timer(TICK_SECONDS, self.tick).start()
        self._show()
```

`add_label` returns a Qt `QLabel`, which the tool updates later with
`setText`. For anything beyond text, `panel.add_widget` takes any Qt widget.
The panel's style applies to the widgets on it, so they match the overlay.
poetk adds a few widgets of its own: `MarkdownView` shows Markdown text,
`GroupedComboBox` is a drop-down list with group headers, and `icon_button`
makes a button that shows only an icon, like the overlay's own; see the
[widgets reference](reference/widgets.md).
Setting `panel.title` changes the title, for example to name what the panel
currently shows.

!!! tip "Follow the theme"

    The user picks the overlay's theme in the options, and it changes right
    away. The panel's style follows it by itself. For what the style can't
    know, use `theme` (`from poetk import theme`), whose functions follow the
    theme too:

    - `theme.style_heading(label)` and `theme.style_dim(label)` make a label
      look like a heading or a hint.
    - `theme.style(widget, lambda colors: f"color: {colors.accent};")` gives
      a widget a style sheet made from the theme's colors.
    - `theme.follow(widget, apply)` calls `apply` with the theme now and on
      each change, e.g. to color what a style sheet can't reach.
    - Draw SVG icons in `theme.ICON_COLOR` (`#c8aa6e`). `icon_button`,
      `panel.icon` and radial menus show them in the theme's accent, and
      `theme.icon(path)` makes such an icon for any other Qt widget.

    A style sheet with fixed colors stays the same in every theme. See the
    [theme reference](reference/theme.md).

!!! tip "No cleanup needed"

    When a tool stops, poetk removes its panels and hotkeys, stops its
    timers and file watchers, and cancels every subscription made through
    the context. Override `stop` only to release resources the tool created
    itself, like a thread or a network connection, or to save its state.
    The example saves the session:

    ```python
        def stop(self) -> None:
            """Save the session for the next start."""
            self._save()
    ```

If `start` or `stop` raises an exception, poetk logs it and skips the tool,
so a broken tool can't take poetk down. An exception in a handler, e.g. of a
client log event, is logged too, and the other tools still get the event.
In tests with pytest-qt, such an exception fails the test.

!!! tip "Logging"

    A tool logs with Python's `logging`, under its module's name. poetk
    writes the entries from `INFO` up to `%APPDATA%\poetk\poetk.log`, and
    to the console if there is one, next to its own:

    ```python
    import logging

    logger = logging.getLogger(__name__)

    logger.info("Loaded %d prices from poe.ninja.", count)
    ```

    Log what helps the user find out what the tool did or why something
    failed, like loading from the web, not every event of the game. In
    tests, pytest's `caplog` fixture shows what the tool logged.

### Panel sizes

A panel is as large as its content, until the user resizes it. Then it keeps
the size the user chose, and the widgets on it share that space like in any
Qt layout: widgets that may grow, like a text view, fill it. If none may
grow in height, like a panel of labels, they stay together at the top. A panel can't
get smaller than the minimum sizes of its widgets, so give widgets that can
shrink a small minimum, and avoid fixed sizes where the content can adapt.

### Controls for interactive mode

Buttons and other controls are of no use while the overlay is passive, as
the player can't click them. Mark them with `set_interactive_only`, and
poetk shows them only in interactive mode:

```python
self.reset_button = icon_button(ICONS / "reset.svg", "Start a new session")
self.reset_button.clicked.connect(self.reset)
panel.add_widget(self.reset_button)
panel.set_interactive_only(self.reset_button)
```

The widget can also sit inside another widget on the panel. A panel the
user resized gives back the space of such widgets in passive mode, as one
that keeps its own size does: their width if they sit beside the others,
like a list left of a note, else their height.

### More panels

Most tools need one panel. A tool can add more with
`self.context.add_panel`, for example an editor next to what the tool
shows:

```python
self.editor = self.context.add_panel("editor", "Route editor", on_demand=True)
self.editor.add_widget(RouteEditor())
```

The first argument tells the tool's panels apart, and identifies the panel
when poetk remembers where the user moved it, so keep it stable.

`self.context.remove_panel(panel)` removes such a panel again, for example
one the user added and now closes. poetk keeps its position and size for a
panel added later with the same key.

With `on_demand=True`, the panel works like the options: it is closed until
the tool calls `self.editor.open()`, for example from a button on its main
panel, and it stays open until the tool calls `self.editor.close()`. If
the user minimized it, `open()` shows it again. A tool that opens the panel
in `start` calls `open(keep_minimized=True)` instead, so that it stays
minimized across restarts. While the overlay is passive, it is hidden, and it
comes back in interactive mode. Panels shown on demand appear next to the
options, as wide as their content, and the user can't hide them in passive
mode, as they only show in interactive mode anyway.

With `temporary=True`, the panel shows only for a moment, like the price
check of Exiled Exchange 2. `open()` makes the overlay interactive and shows
the panel alone, without the other panels and the icon bar, and without
darkening the game. As soon as the overlay is passive again, for example
because the user clicked next to the panel, the panel is closed. Open it from
a hotkey, for the item under the mouse:

```python
self.check = self.context.add_panel("check", "Price check", temporary=True)
self.context.add_hotkey("Ctrl+D", self.check.open)
```

A temporary panel is as tall as the screen. It opens next to the game's
inventory if the mouse is on the right half of the screen, else next to its
stash. `open(at=(x, y))` decides by another point than the mouse. The user
can't move, minimize or hide it, and can resize it only until poetk quits.
`close()` closes it and makes the overlay passive. Opening the options from its
menu closes it too.

To let the user close a panel, give it a close handler: a × then shows in
its title in interactive mode, and calls the handler, which does the
closing:

```python
self.editor.close_handler = self.editor.close
```

### Minimized panels

The user can minimize any panel with the button in its title. A button in
the overlay's icon bar, next to the options icon, then brings it back. It shows the first letters of the
panel's title, such as *RE* for *Route editor*, or an icon the tool gives
the panel:

```python
self.editor.icon = Path(__file__).with_name("icons") / "route.svg"
```

A tool's own `open` doesn't show a minimized panel; the user does, with its
button.

### Hiding panels

The user can hide a panel in passive mode with the eye button in its menu.
A tool can do the same with `panel.hidden_when_passive = True`, for
example from a hotkey, and read it the same way. poetk remembers the
setting either way, and shows hidden panels faded in interactive mode.

A panel that has nothing to show while the player plays, like an empty
list, can hide itself with `panel.interactive_only = True` until it has
something again. That's the tool's choice rather than the user's: poetk
doesn't remember it, and the panel isn't faded in interactive mode.

## 4. React to the game

`self.context.subscribe` calls a handler for every new event of a type. The
example tool counts the areas the player enters, and the deaths of the
character chosen in its options:

```python
    def _enter_area(self, event: AreaEntered) -> None:
        self.session.areas_entered += 1
        self._area = event.name
        self._seconds_in_area = 0
        self._save()
        self._show()

    def _die(self, event: CharacterSlain) -> None:
        if self._counts(event.character):
            self.session.deaths += 1
            self._save()
            self._show()

    def _counts(self, character: str) -> bool:
        """Whether the options count what happens to ``character``."""
        wanted = self.context.config.character
        return wanted is None or character == wanted
```

`LevelUp`, `CharacterSlain` and the chat events name any character in the
player's area, also party members, so a tool that only cares about the
player's own character lets the user name it, like the example does.

These events are available:

| Event              | When                                          |
| ------------------ | --------------------------------------------- |
| `AreaGenerated`    | The game generates an area (id, level, seed). |
| `AreaEntered`      | The player enters an area (readable name).    |
| `LevelUp`          | A character in the area reaches a new level.  |
| `CharacterSlain`   | A character in the area dies.                 |
| `PlayerJoinedArea` | Another player joins the area.                |
| `PlayerLeftArea`   | Another player leaves the area.               |
| `ChatMessage`      | A chat message or whisper.                    |
| `GameFocusChanged` | The game window gains or loses focus.         |
| `AfkModeChanged`   | AFK mode turns on or off.                     |
| `LogLine`          | Any line of the log, also unrecognised ones.  |

Their fields are listed in the [client log reference](reference/client-log.md).
Only lines the game writes while poetk runs become events. For those from before,
use `read_past_events`. The log can have millions of lines, so name a text that
the lines have in them, which is a lot faster:

```python
deaths = self.context.read_past_events(CharacterSlain, containing="has been slain")
```

`AreaGenerated` names the area by its id, because zone names aren't unique.
`bundled_zones().name(area_id)` looks up the zone's name, and `ZonePicker`
lets the user choose a zone by name. See the [zones reference](reference/zones.md).

### Game data

`game_data` has the game's items, mods, currency, essences, omens and runes,
with pictures and the names in every language of the game:

```python
from poetk import game_data

orb = "Metadata/Items/Currency/CurrencyAddModToRare"
game_data.currency()[orb].name  # "Exalted Orb"
game_data.picture(orb)  # the path of a PNG file
game_data.unique_picture("Mageblood")  # unique items have no id
game_data.translation(game_data.Language.GERMAN).items[orb]
```

Nearly everything is found by the game's id, as names aren't unique. The data is
read when it is first needed, which takes a few milliseconds.

It also knows what can be used on which item. Describe the item, and ask:

```python
ring = game_data.base_items()["Metadata/Items/Rings/FourRing1"]
item = game_data.Item(base=ring, level=80, rarity=game_data.Rarity.MAGIC)

game_data.obstacle(orb, item)  # "It needs a rare item, and this one is magic."
game_data.usable_on(item)  # the ids of everything that can be used on it
game_data.rollable_mods(ring, item.level)  # the mods that can roll on it
```

The data is from the version of the game that `game_data.version()` says. It is
updated with poetk, so after a patch it can be older than the game.

`game_data.weights` says how likely mods are. These are estimates of players
from [poe2db](https://poe2db.tw/us/weightings), and their license,
[CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/), applies to
your tool too: name poe2db and Krakenbul where you show them, and don't use them
commercially. See the [game data reference](reference/game-data.md).

### The league

`self.context.league` is the league that the user plays in. Unless they chose
another in poetk's options, it is the current softcore challenge league.
`self.context.on_league_changed` calls a handler when they choose another one:

```python
self._show(self.context.league)
self.context.on_league_changed(self._show)
```

The league's `id` is how poe.ninja's API names it. `bundled_leagues()` lists all
leagues, the current one first. poetk ships the list, so a league that started
after the poetk the user runs isn't in it. See the
[leagues reference](reference/leagues.md).

`League.is_permanent` tells leagues like *Standard* from challenge leagues. Some
currency and omens are left over from earlier leagues, and players can only get
them in permanent ones:

```python
if game_data.is_standard_only(omen.id) and not self.context.league.is_permanent:
    ...  # the player can't have it
```

### Prices

`self.context.prices` has the prices of items on poe.ninja, in the
league that the user plays in. poetk shares them between all tools, so that
poe.ninja gets few requests: they load only once a tool calls `update()`, and
again only when they are an hour old. A tool calls it when it is about to show
prices, and shows them from `on_prices_changed`:

```python
self.context.on_prices_changed(self._show_price)
self.context.prices.update()


def _show_price(self) -> None:
    price = self.context.prices.find("Divine Orb")
    if price is not None:
        units = {PriceUnit.ADAPTIVE}
        self.label.setText(", ".join(format_prices(price.times(3), units)))
```

`loading`, `error` and `problems` say whether the prices load, and why some
didn't. In tests, `FakeNinja` from `poetk.testing` stands in for poe.ninja:

```python
with FakeNinja() as ninja:
    ninja.set_prices("Currency", NinjaItem("Divine Orb", 1))
    tester = ToolTester(MyTool, tmp_path, ninja=ninja)
```

See the [prices reference](reference/prices.md).

### Game focus

`self.context.game_focused` tells whether the game has focus, so the player
is playing. poetk's own windows, like the overlay in interactive mode, don't
take the focus from the game. Unlike `GameFocusChanged` from the client log,
it changes right away, and `self.context.on_game_focus_changed` calls a
handler when it does. The example counts time only while the game has focus,
and saves the session as soon as the game loses it:

```python
    def tick(self) -> None:
        """Count a second if the player is playing: poetk calls it every second."""
        if not self.context.game_focused:
            return
        if not self._paused_while_afk:
            self.session.seconds_played += 1
            if self.session.seconds_played % SAVE_EVERY == 0:
                self._save()
        self._seconds_in_area += 1
        self._show()

    def _follow_focus(self, focused: bool) -> None:
        if not focused:
            self._save()  # The player may be about to close the game.
```

### Hotkeys

`self.context.add_hotkey` calls a handler whenever a shortcut is pressed,
also while the game has focus and the overlay is passive:

```python
from poetk import HotkeyError

try:
    self._remove_hotkey = self.context.add_hotkey("Ctrl+F1", self._start)
except HotkeyError as error:
    self._status.setText(str(error))
```

A shortcut is modifiers plus a letter, digit, `Space`, or `F1` to `F24`.
Let the user choose it with a `Hotkey` option: the options list hotkeys
on their own page and record them as the user presses the keys,
and warn when a hotkey would take a key from the game, like a plain `S`.

```python
from poetk import Hotkey


class TimerConfig(BaseModel):
    start_hotkey: Hotkey | None = None
```

Adding one fails with a `HotkeyError` if it is invalid or already in use,
for example by another program or by poetk's *Toggle interactive mode* hotkey, so show the
error to the user. `add_hotkey` returns a function that removes the hotkey,
for example before adding the newly chosen one when the options change.
poetk removes the tool's hotkeys when it stops. Call a method like this one
when the tool starts and whenever the options change:

```python
    def _set_hotkey(self, config: TimerConfig) -> None:
        """Replace the start hotkey, and tell the user if it can't be used."""
        if self._remove_hotkey is not None:
            self._remove_hotkey()
            self._remove_hotkey = None
        self._status.setText("")
        if config.start_hotkey is None:
            return
        try:
            self._remove_hotkey = self.context.add_hotkey(
                config.start_hotkey, self._start
            )
        except HotkeyError as error:
            self._status.setText(f"Start hotkey: {error}")
```

### Actions

Players can also use a tool's hotkeys without a key, for example from
[their own menus](menus.md). For that, add an action for each
`Hotkey` option once, when the tool starts, whether or not the player set a key:

```python
self.context.add_action("start_hotkey", self._start)
```

The first argument is the name of the option, whose title the action gets. A tool
that only calls `add_hotkey` isn't offered to other tools. Leave out hotkeys that
make no sense there, like one that opens a menu itself.

To offer the actions of other tools yourself, read `self.context.actions`. Each has
an `id` to save, the name of its `tool`, a `title`, and `run` to do it. They come and
go as the player enables and disables tools, which `on_actions_changed` tells:

```python
def _show_actions(self) -> None:
    titles = [f"{action.tool}: {action.title}" for action in self.context.actions]
    self._label.setText("\n".join(titles))
```

### Pressing keys

`press_keys` presses key combinations for the player, for example to paste a text:

```python
from poetk import press_keys

if self.context.game_focused:
    press_keys("Ctrl+V")
```

It lets go of the keys right away, which the game can miss for keys that do
something as long as they are down. Alt, for example, shows the details of an item.
Use `hold_keys` for these. It copies the item under the mouse with the game's own
shortcut, and lets go after 50 milliseconds:

```python
hold_keys("Ctrl+Alt+C", 50)
```

The keys go to the program that has the focus, so check that it is the game. Keys
that the player still holds, like those of the hotkey, don't get in the way. Only
press keys when the player asks for it, with one action in the game for each press
of a hotkey: the game's terms of use don't allow more.

### Writing in the chat

`self.context.write_to_chat` opens the game's chat and sends a command or a
message, for example from a button on the tool's panel:

```python
self.context.write_to_chat("/hideout")
self.context.write_to_chat("@Exile ", send=False)
```

With `send=False`, the chat stays open for the player to go on writing. The
overlay gets passive, so that the game gets the keys. Only send something when
the player asks for it, and one message each time: the game's rules don't allow
more.

### Radial menus

A radial menu shows items in a ring around the mouse, above the game, and
the player clicks one. It suits quick choices while playing, opened from a
hotkey:

```python
from poetk import RadialItem

menu = self.context.add_radial_menu(
    [
        RadialItem("Town", icon=ICONS / "town.svg", value="town"),
        RadialItem("Hideout", value="hideout"),
        RadialItem(
            "Waypoint",
            items=[RadialItem("Act 1", value=1), RadialItem("Act 2", value=2)],
        ),
        RadialItem("Trade", enabled=False),
    ],
    on_chosen=lambda item: self.travel(item.value),
)
self.context.add_hotkey("Ctrl+F3", menu.open)
```

An item has a label, and optionally an icon, a value for the tool, and
sub-items, which open as a new ring with a click; its center then goes back.
Give `items` a function that returns the sub-items if they depend on something
that changes, or lead back to the ring they came from.
Disabled items show dimmed and can't be chosen. A click in the center or
outside the ring, Esc, or switching to another window closes the menu
without a choice. `on_chosen` gets the chosen item after the menu closed and
the game has the focus again, with the mouse back where it was when the menu
opened. `menu.open` opens the menu around the mouse,
or around a point given as `menu.open((x, y))`. Setting `menu.items` changes
the items. poetk removes the menu when the tool stops, or before with
`self.context.remove_radial_menu(menu)`.

### Layers

To draw over the whole screen instead of in a panel, like a heatmap of the
mouse, give a widget to `self.context.add_layer`. poetk stretches it over the
screen, below the panels, and lets the mouse through to the game. It shows
in both modes, while the overlay shows, until the tool hides it:

```python
self.heatmap = HeatmapView()
self.context.add_layer(self.heatmap)
self.heatmap.hide()  # Until the player turns it on.
```

The layer is removed when the tool stops.

### Reading the screen

`self.context.grab_screen` takes a picture of what the screen shows, or of a
part of it, given as `(x, y, width, height)` in the coordinates of layers. A
tool can read the game's interface from it, like the
[Runic Remnant Checker](tools/runic-remnant.md) reads the runes in a book:

```python
image = self.context.grab_screen((0, 0, 600, 800))
ratio = image.devicePixelRatio()  # Above 1 where Windows scales the screen.
```

The picture has the screen's own pixels: divide its coordinates by
`devicePixelRatio()` to draw on a layer where it found something. The
overlay is on the picture too, so don't draw over what you read. Grabbing
takes a few milliseconds and runs on the overlay's thread; read large
pictures in a thread of your own, as the Runic Remnant Checker does. Leave
widgets and timers to the overlay's thread: Qt only allows to change and delete
them there. In tests, set `ToolTester.screen` to the picture the tool should see.

### Timers

To do something after a while, or again and again, like updating a clock,
add a timer. It calls its handler `seconds` after `start`, and then every
`seconds` until `stop`:

```python
self.context.add_timer(1, self.tick).start()
```

With `repeat=False`, it calls the handler only once. Starting a running
timer starts it over, so such a timer can wait for a pause, like the Notes
tool does to save a note once the user stopped typing:

```python
self._autosave = self.context.add_timer(1, self._save_note, repeat=False)
...
self._autosave.start()  # On every keystroke.
```

Timers stop when the tool stops.

## 5. Keep files

Options are for what the user sets. Anything else a tool wants to remember,
like progress, is state. Describe it as a Pydantic model, like options, and
keep it in a state file:

```python
class Session(BaseModel):
    """What the session counted so far, kept until the user resets it."""

    seconds_played: int = 0
    deaths: int = 0
    levels_gained: int = 0
    areas_entered: int = 0


self._session_file = self.context.state_file(Session)
self.session = self._session_file.load()
...
self.session.deaths += 1
self._session_file.save(self.session)
```

The example saves the session whenever it counts something, when the game
loses focus, when the tool stops, and every minute of play, so a crash loses
little of the time played.

`load` never fails: without a saved state, or with one that is no longer
valid, it returns the model's defaults, so the tool starts fresh. `save`
replaces the file only once the new state is written in full, so a crash
while saving keeps the state saved before.

State files live in the tool's data folder, `self.context.data_dir`, which
also takes any other files the tool keeps, like notes or saved runs. Write
those with `save_text`, which, like `save`, keeps what was saved before if
poetk crashes while it writes:

```python
from poetk import save_text

save_text(self.context.data_dir / "notes" / "Atlas.md", markdown)
```

Each
tool has its own folder, `%APPDATA%/poetk/tools/<tool id>/` next to
`config.json`. poetk creates it the first time the tool accesses
`data_dir`, and keeps it when the tool stops or is disabled.

### Watching files

Files a tool reads may change outside poetk, like a note the user edits in
another editor. A file watcher calls its handler when one of its `paths`
changes:

```python
self._watcher = self.context.add_file_watcher(self._reload)
self._watcher.paths = [route_file]
```

Setting `paths` again watches the new paths instead. A watched folder
changes when a file in it is added, renamed or deleted. A file's folder is
watched too, as editors often save a file by replacing it, so changes of
other files there call the handler as well. A file that doesn't exist yet
is watched once it appears. Watchers stop when the tool stops.

## 6. Register the tool

poetk finds tools through the `poetk.tools` [entry point group][entry-points].
The entry point's name is the tool's id, and its value points to the `Tool`
subclass:

```toml
[project.entry-points."poetk.tools"]
session-stats = "poetk_session_stats:SessionStatsTool"
```

The id names the tool's section in `config.json` (`"tools": {"session-stats": …}`),
and identifies its panel in `layout.json`. Keep it stable: changing it loses the
user's settings.

After `uv sync`, start poetk with `uv run poetk`. The tool's panel appears on
the overlay, and its tab in the options.

[entry-points]: https://packaging.python.org/en/latest/specifications/entry-points/

## 7. Test the tool

A tool is easy to test without the game. `poetk.testing.ToolTester` runs
it like poetk does, with its own options, client log, overlay and data folder
in a folder of the test. Each test does what the user or the game would:

- `tester.log` writes a line to the client log like the game does.
- `tester.config = ...` changes the options.
- `tester.hotkeys.press` presses one of the tool's hotkeys.
- `tester.run_action` runs the action of one of the tool's hotkeys, and
  `tester.actions` holds those of all tools, to add some of other tools.
- `tester.league = ...` chooses another league.
- `tester.mode` and `tester.game_focused` switch the overlay's mode and
  the game's focus.
- `tester.chat` has what the tool sent in the game's chat, and
  `tester.chat_draft` what it wrote there without sending it.
- `tester.panels` are the tool's panels. `tester.resize` resizes one like
  the user, and `tester.frame` gives the widget that shows it, e.g. to check
  its size after `tester.show()` put the overlay on the screen.
- `tester.start()` again restarts the tool.

The example tool's tests start with these; the clock's ticks are called
directly, so the tests don't have to wait:

```python
--8<-- "tools/session-stats/tests/test_tool.py:1:88"
```

The tests need [pytest-qt](https://pytest-qt.readthedocs.io/) for the Qt
application behind the overlay: its ``qapp`` fixture provides it.

See the [API reference](reference/index.md) for everything the framework
offers.
