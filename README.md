# poetk

**Path of Exile Toolkit**: an in-game overlay for Path of Exile 2, and a
Python framework for building the tools that run in it.

> [!NOTE]
> poetk is in early development. Until version 1.0.0, a new minor version
> may break the framework API: see the [changelog](CHANGELOG.md).

## What it does

poetk sits as a transparent overlay above the game window. Tools place small
panels on it to show you information while you play: where you are, what
just happened, whatever a tool decides is useful.

- **Only over the game:** the overlay is visible while the game has focus,
  and disappears when you switch to another window.
- **Passive and interactive mode:** by default the overlay stays out of your
  way and every click goes to the game. Press `Ctrl+Shift+Space` to interact
  with it. Press it again or click anywhere outside the panels to go back.
  While interacting, drag a panel by its title to move it. poetk remembers
  where you put it. Hover over a panel to show its menu: reset its position,
  or hide it in passive mode.
- **One options panel for everything:** poetk's own settings and every tool's
  options in one place, right on the overlay. Click the cogwheel to open it.
- **Lives in the system tray:** close poetk from its tray icon.
- **Reads the game's client log:** area changes, level-ups, chat, and more
  become events that tools can react to.

poetk supports **Path of Exile 2 on Windows**. Path of Exile 1 support is
planned for later.

The documentation, for players and tool authors, is at
[bepz.github.io/poetk](https://bepz.github.io/poetk/). It shows the latest
release.

## Running poetk

Download one of these from the latest release in Releases:

- `poetk-win-Setup.exe` installs poetk for your Windows user, without admin
  rights, with shortcuts on the desktop and in the Start menu.
- `poetk-win-Portable.zip` needs no installation: unzip it anywhere and start
  `poetk.exe`.

Neither needs Python, and both update themselves: poetk offers new releases
on its overlay. The release also has the documentation to download.

To run it from source instead, for example to write tools, you need
[uv](https://docs.astral.sh/uv/):

```sh
git clone <repository-url>
cd poetk
uv run poetk
```

uv installs the right Python version (3.14) and all dependencies on first
run.

## Writing a tool

A tool is a Python package with a `Tool` subclass. poetk handles the
overlay, the options panel, and saving settings, so the tool only
describes what it shows and which options it has.

```python
from pydantic import BaseModel, Field

from poetk import AreaEntered, Tool


class AreaConfig(BaseModel):
    prefix: str = Field(default="You are in", title="Prefix")


class AreaTool(Tool[AreaConfig]):
    name = "Current area"
    config_model = AreaConfig

    def start(self) -> None:
        self._label = self.context.panel.add_label("Waiting for area...")
        self.context.subscribe(AreaEntered, self._show_area)

    def _show_area(self, event: AreaEntered) -> None:
        self._label.setText(f"{self.context.config.prefix}: {event.name}")
```

Register it in your package's `pyproject.toml`, and poetk finds it on
startup:

```toml
[project.entry-points."poetk.tools"]
area = "poetk_area:AreaTool"
```

Its options show up in poetk's options panel automatically, built from the
Pydantic model's fields, titles, and validation rules.

[`tools/session-stats`](tools/session-stats) contains a complete example
tool with tests: Session Stats, the statistics of your play session.
The [tool guide](docs/writing-tools.md) walks through it step by step.

### Client log events

| Event              | When                                          |
| ------------------ | --------------------------------------------- |
| `AreaGenerated`    | The game generates an area (id, level, seed)  |
| `AreaEntered`      | You enter an area (readable name)             |
| `LevelUp`          | A character in the area reaches a new level   |
| `CharacterSlain`   | A character in the area dies                  |
| `PlayerJoinedArea` | Another player joins the area                 |
| `PlayerLeftArea`   | Another player leaves the area                |
| `ChatMessage`      | A chat message or whisper                     |
| `GameFocusChanged` | The game window gains or loses focus          |
| `AfkModeChanged`   | AFK mode turns on or off                      |
| `LogLine`          | Any line of the log                           |

## Development

```sh
uv sync                      # set up the environment
uv run pytest                # run the tests (100% coverage required)
uv run ty check              # type check
uv run ruff format .         # format
uv run ruff check .          # lint
uv run zensical serve        # preview the documentation
```

The repository is a uv workspace: the framework and application live in
`src/poetk/`, and built-in tools live in `tools/<name>/`, each as its own
package.

[AGENTS.md](AGENTS.md) describes the conventions for code, tests, and
commits (also for AI coding agents).

Commits follow [Conventional Commits](https://www.conventionalcommits.org/).

## Building for Windows

poetk can be built as a folder with `poetk.exe`, for players without Python
or uv. On Windows, run:

```sh
uv run python scripts/build_windows.py
```

It builds `dist/poetk/` with [PyInstaller](https://pyinstaller.org), with
all built-in tools. Next to `poetk.exe` it puts poetk's `LICENSE.txt` and
`THIRD-PARTY-NOTICES.txt` with the licenses of everything bundled: Python, Qt
(LGPLv3, with where to get its source), and the Python packages, whose
license texts come from their installed metadata. The LGPL and GPL texts, and
those of packages that come without one, are in `scripts/licenses/`. Then it
starts the built `poetk.exe` once, with a data folder of its own and without
showing anything, and fails unless every tool starts.
PyInstaller only builds for the system it runs on, so this needs Windows.

CI builds it too: the repository is mirrored to GitHub, whose workflow in
`.github/workflows/` runs the same checks as Forgejo's, plus a Windows job
that runs the tests on Windows and builds `dist/poetk/`. It then packs the
folder with [Velopack](https://velopack.io/)'s `vpk` into the installer, the
portable zip, and the packages that installed poetk updates itself from,
with the release's section of the changelog, which poetk shows when it
offers the release. Packing needs the .NET SDK, so it only happens in CI. Forgejo only reads
`.forgejo/workflows/`, so it skips the Windows job. Pushing a tag creates a
release: see [Releasing](#releasing).

The build isn't code-signed, so Windows shows a SmartScreen warning on its
first start: *More info → Run anyway*.

## Releasing

poetk and its built-in tools are released together, under one version that
follows [Semantic Versioning](https://semver.org/). Until 1.0.0, a breaking
change raises the minor version. To release:

1. On a clean, up-to-date `main`, run:

   ```sh
   uv run python scripts/release.py
   ```

   It picks the next version from the commits since the last release with
   [git-cliff](https://git-cliff.org/), unless you give one, e.g.
   `scripts/release.py 0.2.0`. It sets every package to that version, writes
   `CHANGELOG.md`, commits both as `chore(release): <version>`, and tags the
   commit `v<version>`.
2. Read the new section of `CHANGELOG.md`. If it's wrong, undo with
   `git tag -d v<version>` and `git reset --hard HEAD~1`, fix, and start over.
3. Push the commit and the tag: `git push origin main v<version>`.
4. The GitHub mirror then checks that the tag names the packages' version,
   runs the checks, builds poetk and the documentation, and publishes the
   documentation on GitHub Pages. It creates the release with its changelog
   section as notes, the documentation, the installer, the portable zip, and
   Velopack's packages and `releases.win.json`, from which installed poetk
   finds and downloads the release. The downloaded documentation,
   `poetk-<version>-docs.zip`, opens without a web server.

## Comparing leagues

`scripts/compare_leagues.py` opens a page in the browser with a graph of how prices develop
over the leagues of Path of Exile 2, each from its first day to its last. It is
a program of its own: it runs without poetk, and no release includes it.

```sh
uv run scripts/compare_leagues.py         # Ctrl+C stops it
uv run scripts/compare_leagues.py --edit  # change it or explore the prices
```

The page is a [marimo](https://marimo.io/) notebook, `scripts/league_notebook.py`,
with the prices in [Polars](https://pola.rs/) and the graph from
[Altair](https://altair-viz.github.io/).

- Check the leagues, and up to six items, to compare.
- Scroll over the graph to zoom, drag to move, and double-click to see all days
  again. Move the mouse over it to see the prices of a day.
- Show prices in exalted, divine or chaos orbs. *Logarithmic* fits cheap and
  expensive items into one graph.

poe.ninja's API has no prices of the past, so they come from the
[history of the currency exchange](https://www.pathofexile.com/developer/docs/reference#currencyexchange)
that Grinding Gear Games publishes. A day's price is the average of the trades
from 18:00 to 19:00 UTC, so rare items have none on some days. Hardcore and
private leagues are left out. The history up to the last run of
`scripts/update_price_history.py` is in the repository, and the page downloads
the days since then.

## Zone data

The list of campaign zones is in `src/poetk/zones.json`.

Besides its id and name, each zone has its area level, whether it is a town
and has a waypoint, its parent town, its bosses, the zones its exits lead to,
and its stage: zones that the same quest progress opens share a stage.

The zones are listed in campaign order, which tools can rely on: each
act's stages one after another, each stage along its paths. Zones the
game never opens through quest progress are left out.

## Game data

The game's items, mods, currency, translations and pictures are in
`src/poetk/game_data/files/`. They come from poe-automine, our datamining tool.
To update them after a patch of the game, let it export its minified files, then
run:

```sh
uv run python scripts/update_game_data.py ../poe-automine/data
```

What can be used on which item is partly in the game's descriptions only, so
`src/poetk/game_data/_usage.py` has rules written by hand. The script lists every
description that changed. Check the rules, then confirm that with
`scripts/update_game_data.py --rules-checked`. Until then, a test fails.

## License

poetk is free software under the [MIT License](LICENSE). That doesn't cover the
game's data and pictures, which are © Grinding Gear Games, and the weights of
mods in `src/poetk/game_data/files/weights.json`, which are by Krakenbul and the
Prohibited Library Discord, from [poe2db](https://poe2db.tw/us/weightings), under
[CC BY-NC-SA 3.0](https://creativecommons.org/licenses/by-nc-sa/3.0/). The Windows build
bundles Python, Qt, and other open-source software under their own licenses,
listed in its `THIRD-PARTY-NOTICES.txt`.

## Disclaimer

This product isn't affiliated with or endorsed by Grinding Gear Games in any
way. Path of Exile is a trademark of Grinding Gear Games.
