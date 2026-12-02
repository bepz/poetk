# Writing tools

A tool is a Python package with a `Tool` subclass. poetk takes care of the
overlay, the options, and saving settings, so a tool only describes what it
shows, which options it has, and which game events it reacts to.

This guide walks through the example tool that ships with poetk, in
`tools/example`. It greets the player by a configurable name, shows the
character level they're working towards, and the area they're in:

```python
--8<-- "tools/example/src/poetk_example/__init__.py"
```

## 1. Create the package

poetk isn't published on PyPI yet, so for now tools live in the poetk
repository as packages of its [uv workspace][workspace], one folder per tool:

```text
tools/example/
  pyproject.toml
  src/poetk_example/__init__.py
  tests/test_example_tool.py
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
class ExampleConfig(BaseModel):
    """Options of the example tool."""

    name: str = Field(
        default="Exile",
        min_length=1,
        title="Name",
        description="Who to greet.",
    )
    target_level: int = Field(
        default=90,
        ge=1,
        le=100,
        title="Target level",
        description="The character level you're working towards.",
    )
```

- `title` is the label in the options, and `description` its tooltip.
- Every field needs a default, so the tool works before the user changes
  anything.
- Validation rules like `min_length`, `ge`, and `le` are enforced. For
  numbers, `ge` and `le` also limit the input field.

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
| `ZoneId`                   | Zones by name, grouped by act, with their area levels |
| `Hotkey`                   | Records the keys the user presses |

Fields can also be optional, like `str | None`: an empty text field then
means `None`, a `ZoneId | None` offers *None* as a choice, and a
`Hotkey | None` can be cleared. Fields of other types are shown read-only.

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

A `ZoneId` is the area id of a zone, such as `G1_1`, which the user picks by
the zone's name:

```python
from poetk import ZoneId


class TimerConfig(BaseModel):
    start_zone: ZoneId = "G1_1"
```

An option type of your own can bring its own editor: put an `OptionEditor`
in its metadata, like `ZoneId` and `Hotkey` do. See the
[options reference](reference/options.md).

Options are optional: a tool that needs none skips this step.

## 3. Write the tool

The tool subclasses `Tool` and sets `name`, which is shown as the title of
its panel and its tab in the options. A tool with options also passes its
model as type parameter and sets it as `config_model`:

```python
class ExampleTool(Tool[ExampleConfig]):
    """Shows a greeting, the target level, and the current area in the overlay."""

    name = "Hello World"
    config_model = ExampleConfig
```

A tool without options leaves both out:

```python
class ClockTool(Tool):
    name = "Clock"
```

Its page in the options only says that it has no options, and has the box to
enable or disable it, like every tool.

poetk calls `start` when the tool is enabled, and `stop` when it's disabled
or poetk closes. Everything the tool may use comes through `self.context`,
a `ToolContext`:

| `self.context.…`         | Use it to…                                                         |
| ------------------------ | ------------------------------------------------------------------ |
| `panel`                  | Show widgets on the tool's overlay panel, which is created on first use. |
| `add_panel`              | Add more panels, also ones that only open on demand.               |
| `config`                 | Read the current option values.                                    |
| `subscribe`              | React to events from the game's client log.                        |
| `on_config_changed`      | React when the user changes the tool's options.                    |
| `mode`                   | Check whether the overlay is in passive or interactive mode.       |
| `on_mode_changed`        | React when the overlay switches between passive and interactive mode. |
| `game_focused`           | Check whether the game has focus, without waiting for the client log. |
| `on_game_focus_changed`  | React right away when the game gains or loses focus.               |
| `state_file`             | Keep state that isn't an option, like progress, between sessions.  |
| `data_dir`               | Keep the tool's own files.                                         |
| `add_hotkey`             | React to a keyboard shortcut, even while the game has focus.       |
| `add_layer`              | Draw over the whole screen, below the panels.                      |

The example tool adds three labels to its panel and keeps them up to date:

```python
    def start(self) -> None:
        """Add the labels and keep them up to date."""
        panel = self.context.panel
        self._greeting = panel.add_label(greet(self.context.config))
        self._target = panel.add_label(target(self.context.config))
        self._area = panel.add_label("Area: unknown")

        self.context.on_config_changed(self._update_options)
        self.context.subscribe(AreaEntered, self._update_area)
```

`add_label` returns a Qt `QLabel`, which the tool updates later with
`setText`. For anything beyond text, `panel.add_widget` takes any Qt widget.
The panel's style applies to the widgets on it, so they match the overlay.
poetk adds a few widgets of its own: `MarkdownView` shows Markdown text,
`GroupedComboBox` is a drop-down list with group headers, and `icon_button`
makes a button that shows only an icon, like the overlay's own; see the
[widgets reference](reference/widgets.md). For widgets that should match the
overlay's look, `theme` has its colors and text styles, such as
`theme.HEADING_STYLE`: `from poetk import theme`.
`panel.set_title` changes the title, for example to name what the panel
currently shows.

!!! tip "No cleanup needed"

    When a tool stops, poetk removes its panels and hotkeys and cancels every
    subscription made through the context. Override `stop` only to release resources the
    tool created itself, like a thread or a network connection.

If `start` or `stop` raises an exception, poetk logs it and skips the tool,
so a broken tool can't take poetk down.

### Panel sizes

A panel is as large as its content, until the user resizes it. Then it keeps
the size the user chose, and the widgets on it share that space like in any
Qt layout: widgets that may grow, like a text view, fill it. A panel can't
get smaller than the minimum sizes of its widgets, so give widgets that can
shrink a small minimum, and avoid fixed sizes where the content can adapt.

### Controls for interactive mode

Buttons and other controls are of no use while the overlay is passive, as
the player can't click them. Mark them with `set_interactive_only`, and
poetk shows them only in interactive mode:

```python
panel = self.context.panel
panel.add_widget(self._area)
panel.add_widget(self._buttons)
panel.set_interactive_only(self._buttons)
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
panel, and it stays open until the tool calls `self.editor.close()`. While the overlay is passive, it is hidden, and it comes back
in interactive mode. Panels shown on demand appear next to the options, as
wide as their content, and the user can't hide them in passive mode, as they
only show in interactive mode anyway.

To let the user close a panel, give it a close handler: a × then shows in
its title in interactive mode, and calls the handler, which does the
closing:

```python
self.editor.set_close_handler(self.editor.close)
```

### Minimized panels

The user can minimize any panel with the button in its title. A button left
of the options icon then brings it back. It shows the first letters of the
panel's title, such as *RE* for *Route editor*, or an icon the tool gives
the panel:

```python
self.editor.set_icon(Path(__file__).with_name("icons") / "route.svg")
```

A tool's own `open` doesn't show a minimized panel; the user does, with its
button.

### Hiding panels

The user can hide a panel in passive mode with the eye button in its menu.
A tool can do the same with `panel.hidden_when_passive = True`, for
example from a hotkey, and read it the same way. poetk remembers the
setting either way, and shows hidden panels faded in interactive mode.

## 4. React to the game

`self.context.subscribe` calls a handler for every new event of a type. The
example tool listens for `AreaEntered`:

```python
    def _update_area(self, event: AreaEntered) -> None:
        self._area.setText(f"Area: {event.name}")
```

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
Only lines the game writes while poetk runs become events.

`AreaGenerated` names the area by its id, because zone names aren't unique.
`bundled_zones().name(area_id)` looks up the zone's name, and `ZonePicker`
lets the user choose a zone by name. See the [zones reference](reference/zones.md).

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
under their own heading and record them as the user presses the keys,
and warn when a hotkey would take a key from the game, like a plain `S`.

```python
from poetk import Hotkey


class TimerConfig(BaseModel):
    start_hotkey: Hotkey | None = None
```

Adding one fails with a `HotkeyError` if it is invalid or already in use,
for example by another program or by the overlay's mode toggle, so show the
error to the user. `add_hotkey`
returns a function that removes the hotkey, for example before adding the
newly chosen one when the options change. poetk removes the tool's hotkeys
when it stops.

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
Disabled items show dimmed and can't be chosen. A click in the center or
outside the ring, Esc, or switching to another window closes the menu
without a choice. `on_chosen` gets the chosen item after the menu closed and
the game has the focus again. `menu.set_items` changes the items, and poetk
removes the menu when the tool stops.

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

## 5. Keep files

Options are for what the user sets. Anything else a tool wants to remember,
like progress, is state. Describe it as a Pydantic model, like options, and
keep it in a state file:

```python
class Progress(BaseModel):
    step: int = 0


self._progress_file = self.context.state_file(Progress)
self._progress = self._progress_file.load()
...
self._progress.step += 1
self._progress_file.save(self._progress)
```

`load` never fails: without a saved state, or with one that is no longer
valid, it returns the model's defaults, so the tool starts fresh. `save`
replaces the file only once the new state is written in full, so a crash
while saving keeps the state saved before.

State files live in the tool's data folder, `self.context.data_dir`, which
also takes any other files the tool keeps, like notes or saved runs. Each
tool has its own folder, `%APPDATA%/poetk/tools/<tool id>/` next to
`config.json`. poetk creates it the first time the tool accesses
`data_dir`, and keeps it when the tool stops or is disabled.

## 6. Register the tool

poetk finds tools through the `poetk.tools` [entry point group][entry-points].
The entry point's name is the tool's id, and its value points to the `Tool`
subclass:

```toml
[project.entry-points."poetk.tools"]
example = "poetk_example:ExampleTool"
```

The id names the tool's section in `config.json` (`"tools": {"example": …}`),
and identifies its panel in `layout.json`. Keep it stable: changing it loses the
user's settings.

After `uv sync`, start poetk with `uv run poetk`. The tool's panel appears on
the overlay, and its tab in the options.

[entry-points]: https://packaging.python.org/en/latest/specifications/entry-points/

## 7. Test the tool

A tool is easy to test without the game. `poetk.testing.ToolTester` runs
it like poetk does, with its own options, client log, overlay and data folder
in a folder of the test. `tester.log` writes a line to the client log like
the game does, `tester.config.update` changes the options, `tester.hotkeys`
presses the tool's hotkeys, and `tester.start()` again restarts the tool.
The example tool's tests:

```python
--8<-- "tools/example/tests/test_example_tool.py:1:61"
```

The tests need [pytest-qt](https://pytest-qt.readthedocs.io/) for the Qt
application behind the overlay: its ``qapp`` fixture provides it.

See the [API reference](reference/index.md) for everything the framework
offers.
