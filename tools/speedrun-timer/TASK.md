# Task: Speedrun Timer

Build the second built-in tool: a timer for campaign runs. It times the run,
lists what happened (zones, level-ups, deaths), saves runs to disk and
compares the current run with a saved one.

## Background

### What poetk provides

- Client log events (`poetk.client_log`):
  - `AreaGenerated(area_id, level, seed)`: the player is about to enter an
    area. Every zone change starts with it.
  - `AreaEntered(name)`: follows `AreaGenerated` once the area is loaded, with
    the area's display name (may be localised).
  - `LevelUp(character, character_class, level)` and
    `CharacterSlain(character)`: logged for every character in the area,
    party members included.
- Log timestamps have a resolution of one second, and the log is polled
  every `POLL_INTERVAL_MS`. The timer therefore measures time itself with a
  monotonic clock and stamps each event with the run time at which it
  arrives. The log timestamp is only kept as the wall-clock time.
- Only lines written while poetk runs become events.
- `ToolContext.data_dir` for the tool's own files, options as a Pydantic
  model, panels with interactive-only controls, and `QFileDialog` on the
  overlay (see the Campaign Buddy).
- Tools can't register global hotkeys yet. The application has one
  `GlobalHotkey` for the overlay toggle. This task adds hotkeys for tools
  (see [Framework change](#framework-change)).

### Boss kills

Boss kills are not tracked. PoE 2 doesn't log them as far as is known:
existing campaign timers like [PoESplit](https://github.com/exilekit/PoESplit)
only read zone changes and level-ups, and players are still asking GGG to
log more events. Revisit if a reliable log line turns up.

## Decisions

| Topic | Decision |
| ----- | -------- |
| Time source | Monotonic clock in the tool. Events are stamped with the run time when they arrive. |
| Timer states | Ready → Running ⇄ Paused → Finished. Reset returns to Ready from any state. |
| Events | Area visits, level-ups and deaths. No party events. |
| Events while paused | Ignored. Pausing also pauses the current area's duration. |
| Characters | Level-ups name the characters in a run. A `character` option filters level-ups and deaths, like in the Campaign Buddy. |
| Auto start / finish | Optional zones (area ids) that start and finish the run. |
| Hotkeys | Start/pause and finish, configurable, via a new framework API. |
| Saving | On request (Save button). File name from the character and the start time, else a file dialog. |
| Comparison | Against one saved run, per zone: difference of the first entry into each zone. |
| Persistence | The current run is kept across restarts and restored paused. |

## The tool

Entry point `speedrun-timer`, name *Speedrun Timer*.

### Options

| Field | Type | Default | Meaning |
| ----- | ---- | ------- | ------- |
| `visible_events` | int, 0–50 | 10 | How many of the latest events the panel shows. |
| `character` | `str \| None` | `None` | Only level-ups and deaths of this character count. Empty: everyone's count. |
| `start_zone` | `ZoneId \| None` | `"G1_1"` | Zone that starts the run when the timer is Ready, chosen by name. None: start by hand only. |
| `finish_zone` | `ZoneId \| None` | `None` | Zone that finishes a running run, chosen by name. None: finish by hand only. |
| `runs_folder` | `Path \| None` | `None` | Where runs are saved. Empty: `runs/` in the data folder. |
| `compare_run` | `Path \| None` | `None` | A saved run to compare with. |
| `start_pause_hotkey` | `str \| None` | `None` | Global shortcut for start/pause/resume, e.g. `Ctrl+F1`. |
| `finish_hotkey` | `str \| None` | `None` | Global shortcut for finish. |

### Timer

- **Start** (Ready): the run starts at 0 and records the wall-clock start
  time.
- **Pause** / **Resume** (Running / Paused): one button whose label follows
  the state.
- **Finish** (Running or Paused): stops the clock for good and closes the
  current area visit. Nothing changes a finished run except Reset.
- **Reset**: discards the run and returns to Ready. If the run has changed
  since it was last saved, ask first.
- **Save**: see [Saving runs](#saving-runs). Available in every state but
  Ready.
- With `start_zone` set, an `AreaGenerated` with that id starts the run when
  the timer is Ready. That area is the run's first area visit.
- With `finish_zone` set, an `AreaGenerated` with that id finishes a running
  run. It is recorded as the last area visit, with no duration.
- Keep the timer and event logic free of Qt: a plain class that takes the
  current monotonic time as an argument, so tests don't need to wait.

### Events

- **Area visit**: starts at `AreaGenerated` (area id), takes its name from
  the following `AreaEntered`, and ends at the next `AreaGenerated` or
  when the run finishes. Its duration is run
  time, so pauses don't count. The current visit's duration grows live.
- **Level-up**: character and level.
- **Death**: character.
- Each event keeps the run time at which it happened and the log
  timestamp.

### Panel

From top to bottom:

1. The run time, large: `h:mm:ss.t` (hours only from one hour on). It is
   updated about ten times a second while running.
2. The comparison with `compare_run`, if set: the difference at the latest
   zone both runs have entered, green when ahead, red when behind.
3. The latest `visible_events` events, oldest at the top, newest at the
   bottom:
   - `12:34  The Grelwood  2:05` (area visit: run time entered, name,
     duration), plus the difference to the compared run on the first entry
     of a zone,
   - `13:10  Level 8` (with the character's name when more than one
     character is in the run),
   - `14:02  Death` (likewise).
4. In interactive mode: Start/Pause/Resume, Finish, Reset and Save, as icon
   buttons like the Campaign Buddy's controls.

Before the first event the list says how the run starts: "Enter <zone> or
press Start." (with the zone's name from `poetk.zones`), or just "Press
Start.". Areas the game hasn't named are named from the zone list too.

### Saving runs

- The run's characters are the names from level-ups during the run, after
  the `character` filter.
- Exactly one character: save without asking to
  `<runs folder>/<character>_<start time as YYYY-MM-DD_HH-MM-SS>.json`.
  Saving the same run again overwrites that file.
- None or several: open a save dialog in the runs folder with the start
  time as the suggested name.
- Saving remembers the file, so Reset doesn't ask when nothing changed since.
- Saving a run that is still running saves its current state. The run goes
  on.

### Run file format

```json
{
  "started_at": "2026-12-12T18:03:12",
  "time": 5025.4,
  "finished": true,
  "characters": ["Exile"],
  "events": [
    { "type": "area", "time": 0.0, "logged_at": "2026-12-12T18:03:12", "area_id": "G1_1", "name": "The Riverbank", "duration": 95.2 },
    { "type": "level", "time": 40.1, "logged_at": "2026-12-12T18:03:52", "character": "Exile", "level": 2 },
    { "type": "death", "time": 61.8, "logged_at": "2026-12-12T18:04:14", "character": "Exile" }
  ]
}
```

- Times are seconds of run time. Validated with Pydantic; events are a
  discriminated union on `type`. Unknown keys are rejected.
- `duration` is `null` for a visit that is still going on.
- Written pretty-printed (2-space indent, UTF-8), like Campaign Buddy routes.

### Comparison

- The compared run's split for a zone is the `time` of its first visit to
  that area id. The current run's difference at a zone is its own first
  entry time minus the compared one. Zones only one run visited have no
  difference.
- An invalid or missing `compare_run` shows a short message instead of the
  difference. The rest of the panel works as usual.

### Persistence

- The current run is saved to `state.json` in the data folder on every
  change of state or event, along with the saved file it belongs to.
- On start, a Running run is restored as Paused at its last saved run time:
  time while poetk was closed isn't counted and events from then are lost.
  The current area visit continues once resumed.

## Framework change

Tools need global hotkeys, so the timer can be used without switching to
interactive mode.

- Add `ToolContext.add_hotkey(shortcut: str, handler: Callable[[], None])`,
  returning a function that removes it, like `subscribe`. Shortcuts use the
  format of the overlay's toggle shortcut (`parse_shortcut`).
- `GlobalHotkey` (or a new manager next to it) supports several hotkeys,
  each with its own id for `RegisterHotKey`.
- A shortcut that can't be registered (invalid, or taken by another program
  or by the overlay toggle) is logged, and the tool learns about it so it
  can say so on its panel. Decide the exact API when implementing; keep it
  as simple as `subscribe`.
- Hotkeys of a tool are removed when it stops (`ToolContext.close`).
- The tool re-registers its hotkeys when its options change.
- Document it in `docs/writing-tools.md` (context table and a short section).
- This is a separate commit in the root package, before the tool.

## Package

```text
tools/speedrun-timer/
  pyproject.toml          poetk-speedrun-timer, one entry point
  README.md
  src/poetk_speedrun_timer/
    __init__.py
    run.py                Pydantic run model, loading and saving
    timer.py              timer states, events and comparison, no Qt
    panel.py              the panel's widgets
    tool.py               the Speedrun Timer tool
    icons/
  tests/
```

The module split is a suggestion; follow the codebase's patterns. The
package skeleton exists already (`pyproject.toml`, README, empty
`__init__.py`) and is in the root `dev` dependency group. Still to do: the
entry point, and `poetk_speedrun_timer` in `[tool.coverage.run] source` once
it has code.

```toml
[project.entry-points."poetk.tools"]
speedrun-timer = "poetk_speedrun_timer.tool:SpeedrunTimer"
```

## Documentation

- New user docs page `docs/speedrun-timer.md` (and nav entry): the timer
  and its controls, events, auto start/finish, hotkeys, saving and the run
  file format, comparison.
- `docs/writing-tools.md`: `add_hotkey`.

## Testing

All checks from `AGENTS.md` must pass, with 100% coverage. Cover at least:

- Timer: state transitions and which actions each state allows, run time
  across pauses, auto start and finish, events ignored while not running.
- Events: area visit durations (across pauses, at finish), names from
  `AreaEntered`, the `character` filter for level-ups and deaths.
- Saving: file name with one character, the dialog with none or several,
  overwriting on a second save, Reset asking only with unsaved changes.
- Run model: round trip, unknown keys, event types.
- Comparison: first entries only, zones missing from either run, invalid
  compare file.
- Persistence: restore as paused, saved file remembered.
- Panel: time format, number of visible events and their order, interactive
  controls.
- Framework: `add_hotkey`, removal on stop, failing registration.

## Order of work

One commit per step, straight to `main`:

1. `feat(tool): let tools register global hotkeys`: framework change, tests,
   docs.
2. `feat(speedrun-timer): time runs and list their events`: run model,
   timer, panel, tool, persistence.
3. `feat(speedrun-timer): save runs`.
4. `feat(speedrun-timer): compare with a saved run`.
5. `feat(speedrun-timer): control the timer with hotkeys`.
6. `docs(speedrun-timer): document the speedrun timer` (or fold into the
   steps above).

## Out of scope

Ideas for later:

- Boss kills (see [Boss kills](#boss-kills)) and party events.
- Manual splits and named split lists.
- Load-time-removed time (`AreaGenerated` to `AreaEntered` is roughly the
  loading screen).
- Best-segment ("gold") times and sum of best.
- Per-act summaries.
- A list of saved runs on the overlay.
- Reading existing log content, e.g. to recover time while poetk was closed.
