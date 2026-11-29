# Task: Campaign Buddy

Build the first real built-in tool: a companion for the Path of Exile 2
campaign. It follows the player through a route they wrote themselves and
shows the notes for where they are. A second tool in the same package edits
these routes on the overlay.

## Background

### The campaign

As of patch 0.5.x the campaign is Acts 1–4 (about levels 1–53), then three
interludes (about levels 54–64), then the endgame town. Version 1.0 releases
on 2026-12-11 and adds Acts 5 and 6. According to poe2db, the interludes
then leave the campaign and their zones move into the endgame. The new
area ids are unknown until then, so nothing about specific zones may be
hard-coded: routes are user data, and the zone list is generated (see
[Zone list](#zone-list)).

The route through the campaign is not linear. Act 3's side zones and Act 4's
islands can be done in different orders, and players return to towns,
earlier zones, hideouts, trials and league zones at any time.

### Area ids

Every zone has a stable, language-independent area id, logged when the game
generates it:

```text
Generating level 4 area "G1_4" with seed 2310045716
```

poetk publishes this as `AreaGenerated(area_id, level, seed)`. The ids encode
the act: `G1_4` (The Grelwood), `G1_town` (Clearfell Encampment), `G4_1_1`
(Isle of Kin), `P2_5` (an interlude zone), `G_Endgame_Town`. Some zones have
several ids for different story states with the same name, e.g. `G2_3a` and
`G2_3` (The Halani Gates) or `G4_8a` and `G4_8b` (Arastas). Display names from
`AreaEntered` are not unique and may be localised, so **the tool matches on
area ids only**. The area level is not a stable key either: interlude zones
scale with the order they are played in.

### What poetk provides

- `AreaGenerated` (area id) for detecting zones, `LevelUp` (character name,
  class, level) for level notes. `LevelUp` is logged for every character in
  the area, including party members.
- Only lines written while poetk runs become events. After a restart the tool
  knows nothing until the next event, so progress must be saved.
- Tools can save options (Pydantic model, `config.json`) but no other state.
  This task adds a data folder per tool (see [Framework change](#framework-change)).
- A panel can be hidden in passive mode by the user (panel menu); the editor
  relies on this.
- File dialogs work on the overlay: the options form already opens a
  `QFileDialog` for `Path` fields (`src/poetk/app/model_form.py`).

## Decisions

| Topic | Decision |
| ----- | -------- |
| Notes unit | An ordered route of steps, grouped into sections. |
| Detection | The route advances **only** when the player enters the zone of the **next** step. Zones not matching the next step never move it. |
| Revisits | Follows from the rule above: a zone that appears twice in the route is two steps (X → Y → X works). |
| Notes source | Only the user's own route files. No bundled notes. |
| Route format | JSON, validated with Pydantic. |
| Progress | One shared progress for all characters, saved across restarts. |
| Correcting progress | Previous/next buttons and a step list in interactive mode. No automatic catch-up. |
| Panel | Current step's notes plus the titles of the next *N* steps. |
| Level notes | Separate from the route, triggered by level-ups of the configured character. |
| Editor | A second tool in the same package, on an overlay panel. |
| Zone picker | Choose zones by name, grouped by act, from a generated zone list. |
| Initial content | Format and tools now; real notes are written after 1.0. |

## Route file format

```json
{
  "name": "Deadeye league start",
  "sections": [
    {
      "name": "Act 1",
      "steps": [
        { "zone": "G1_2", "notes": ["Find the Mud Burrow entrance"] },
        { "zone": "G1_3", "notes": ["Kill the Devourer"] },
        {
          "zone": "G1_2",
          "title": "Clearfell, again",
          "notes": ["Go on to The Grelwood"]
        }
      ]
    }
  ],
  "levels": [
    { "level": 12, "notes": ["Swap to Lightning Arrow"] }
  ]
}
```

| Field | Type | Meaning |
| ----- | ---- | ------- |
| `name` | string, required | Shown in the editor and the companion's step list. |
| `sections` | list | Ordered groups of steps, e.g. acts. Named freely; they only structure the display. The route runs through all sections as one sequence. |
| `sections[].name` | string, required | Shown above the step on the panel and as a group in the step list. |
| `sections[].steps` | list | The section's steps, in order. |
| `steps[].zone` | string, required | Area id that starts this step. |
| `steps[].title` | string, optional | Shown instead of the zone's name. Defaults to the name from the zone list, or the id for unknown zones. |
| `steps[].notes` | list of strings | Plain text, shown as a list. May be empty. |
| `levels` | list | Level notes, see below. |
| `levels[].level` | int, 1–100 | Character level that shows the note. Unique within the file. |
| `levels[].notes` | list of strings | Plain text, shown as a list. |

- `sections`, `steps`, `notes` and `levels` default to empty lists.
- Unknown keys are rejected, so typos surface as errors instead of being
  ignored.
- An empty route (no steps) is valid; the panel says there is nothing to show.

## The companion tool

Entry point `campaign-buddy`, name *Campaign Buddy*.

### Options

| Field | Type | Default | Meaning |
| ----- | ---- | ------- | ------- |
| `route_file` | `Path \| None` | `None` | The route to follow. |
| `upcoming_steps` | int, 0–10 | 3 | How many following step titles to show. |
| `character` | `str \| None` | `None` | Only level-ups of this character trigger level notes. Empty: every level-up counts. |

### Progress

- The current step is an index into the route's steps (all sections
  flattened). A new route starts at the first step.
- On `AreaGenerated`, if the next step exists and its `zone` equals the area
  id, advance to it. Nothing else changes the step automatically.
- Previous/next buttons move one step; the step list (grouped by section,
  showing titles) jumps to any step. Both are only usable in interactive
  mode.
- Saved in the tool's data folder (`state.json`): the route file it belongs
  to, the step index, the last known character level and the dismissed level
  notes. Saved on every change.
- When `route_file` changes, progress for the old route is discarded and the
  new route starts at its first step.
- The companion reloads the route when the file changes on disk (e.g. saved
  by the editor), keeping the step index, clamped to the new route's length.
- Keep the progress logic free of Qt (a plain class or functions taking the
  route and events), so it is easy to test.

### Level notes

- A `LevelUp` counts if `character` is empty or equals the event's
  character name. It sets the last known level.
- The active level note is the one with the highest `level` ≤ the last known
  level that hasn't been dismissed. It stays until a higher one becomes
  active or the user dismisses it (button, interactive mode).
- Before the first counted level-up (and with nothing saved) there is no
  active level note.

### Panel

From top to bottom:

1. Section name and the current step's title.
2. The current step's notes as a list.
3. The titles of the next `upcoming_steps` steps, dimmed.
4. The active level note, if any, with its level and a dismiss button.
5. In interactive mode: previous/next buttons and the step list.

States without a route:

- No `route_file` set: "Choose a route file in the options."
- File missing or invalid: a short message naming the file and the first
  validation error. Fix the file and the companion picks it up on the next
  change on disk.

## The editor tool

Entry point `campaign-buddy-editor`, name *Campaign Buddy Editor*. No options.
Lives on an overlay panel; users hide it in passive mode with the panel menu.

- **Files:** New, Open…, Save, Save as… (`QFileDialog`, JSON filter). The
  panel shows the file name and whether there are unsaved changes. Remember
  the last opened file in the tool's data folder and reopen it on start.
- **Route name:** a text field.
- **Sections:** add, rename, remove, move up/down.
- **Steps:** add, remove, move up/down (also across section boundaries).
  Each step has a zone picker, an optional title, and its notes as a
  multi-line text field (one note per line, empty lines dropped).
- **Zone picker:** a combo box with zones grouped by act (group headers not
  selectable), showing names. Typing jumps to the first zone whose name
  starts with what was typed (Qt's type-ahead), it doesn't filter. Zones with the same
  name show their id as well. An id in the file that the zone list doesn't
  know is shown as the id itself and kept.
- **Level notes:** add, remove, edit level and notes. Kept sorted by level.
- **Preview:** the companion's panel content for the selected step, using
  the same widget-building code as the companion.
- Saving validates with the same Pydantic model as the companion and writes
  pretty-printed JSON (2-space indent, UTF-8).
- Opening an invalid file shows the error and keeps the current route.

## Zone list

A generated, checked-in `zones.json` in the package, used for zone names
and the editor's picker.

- Source: the poe2wiki Cargo `areas` table, which returns every area as
  JSON in one request:
  `https://www.poe2wiki.net/index.php?title=Special:CargoExport&tables=areas&fields=areas.id,areas.name,areas.act,areas.area_level&limit=2000&format=json`
  [poe2db.tw](https://poe2db.tw/us/Interlude) (pages per act, e.g.
  `/us/Act_4`, `/us/Interlude`) lists the same ids and names and serves as
  a cross-check; it has no machine-readable export, so it isn't the source.
- Module `poetk_campaign_buddy.update_zones`, run with
  `uv run python -m poetk_campaign_buddy.update_zones`,
  standard library only (`urllib`, `json`, `html`). It:
  - keeps campaign ids: `^(G|P)\d+_` and `G_Endgame_Town`
  - drops ids ending in `_WorldMap` and names starting with `[DNT`
  - decodes HTML entities in names (`&#039;` → `'`) and strips whitespace
  - groups by act: `G<n>_` → "Act n", `G_Endgame_Town` → "Endgame", and
    the interludes as below (confirmed on poe2db's interlude pages):

    | Ids | Town | Group |
    | --- | ---- | ----- |
    | `P1_*` | The Refuge | Interlude: The Curse of Holten |
    | `P2_*` | The Khari Bazaar | Interlude: The Stolen Barya |
    | `P3_*` | The Glade | Interlude: Doryani's Contingency |

  - sorts zones within a group by area level, then id (for the interludes
    this matches poe2db's order)
  - writes `{"source": "…", "groups": [{"name": "Act 1", "zones": [{"id": "G1_1", "name": "The Riverbank"}, …]}, …]}`
- Rerun after 1.0 to pick up Acts 5 and 6.
- poe2wiki and poe2db both publish under CC BY-NC-SA 3.0. Credit the
  poe2wiki in the tool's README and next to `zones.json` (e.g. a
  `"source"` field in the file), and note the licence there.

## Framework change

Tools need somewhere to keep state that isn't an option.

- Add `ToolContext.data_dir: Path`, a folder for the tool's own files:
  `%APPDATA%/poetk/tools/<tool id>/`, next to `config.json`. Created on first
  access.
- The application passes it when creating contexts; tests pass a `tmp_path`.
- Document it in `docs/writing-tools.md` (context table and a short section).
- This is a separate commit in the root package, before the tool.

## Package

```text
tools/campaign-buddy/
  pyproject.toml          poetk-campaign-buddy, two entry points
  README.md
  src/poetk_campaign_buddy/
    __init__.py
    route.py              Pydantic route model, loading and saving
    progress.py           step and level note logic, no Qt
    zones.py              loading zones.json, name lookup
    zones.json
    update_zones.py       regenerates zones.json
    panel.py              widgets shared by companion and preview
    companion.py          the Campaign Buddy tool
    editor.py             the Campaign Buddy Editor tool
  tests/
```

The module split is a suggestion; follow the codebase's patterns. The
package skeleton exists already (`pyproject.toml`, README, empty
`__init__.py`) and is in the root `dev` dependency group. Still to do: add
`poetk_campaign_buddy` to `[tool.coverage.run] source` in the root
`pyproject.toml` once it has code.

```toml
[project.entry-points."poetk.tools"]
campaign-buddy = "poetk_campaign_buddy.companion:CampaignBuddy"
campaign-buddy-editor = "poetk_campaign_buddy.editor:CampaignBuddyEditor"
```

## Documentation

- New user docs page `docs/campaign-buddy.md` (and nav entry): what the
  tool does, the route file format with an example, how progress works and
  how to correct it, level notes, the editor.
- `docs/writing-tools.md`: `data_dir`.

## Testing

All checks from `AGENTS.md` must pass, with 100% coverage. Cover at least:

- Route model: valid files, defaults, unknown keys, duplicate levels, bad
  levels, round trip through save and load.
- Progress: advancing only on the next step's zone, X → Y → X revisits,
  ignoring other zones and later steps, end of route, previous/next/jump,
  clamping after the route shrinks, route file change resets progress,
  saving and restoring state.
- Level notes: character filter, highest reached note, dismissing, a higher
  note replacing a dismissed one.
- Zones: lookup by id, unknown ids, grouping. The script's filtering and
  grouping as a pure function tested with a small sample; the download
  itself is not tested.
- Companion panel: each state (no route, invalid route, normal, end of
  route), interactive controls, reload on file change.
- Editor: editing operations, save/load round trip, invalid file on open,
  preview.
- `ToolContext.data_dir`.

## Order of work

One commit per step, straight to `main`:

1. `feat(tool): give each tool a data folder` — framework change, tests, docs.
2. `feat(campaign-buddy): add the route model and zone list` — route
   model, update script, generated `zones.json`, coverage source.
3. `feat(campaign-buddy): follow the route and show its notes` — progress,
   level notes, companion tool and panel.
4. `feat(campaign-buddy): edit routes on the overlay` — editor tool.
5. `docs(campaign-buddy): document the campaign buddy` — user docs (or
   fold into 3 and 4 if that reads better).

## Out of scope

- Bundled route notes. The user writes routes after 1.0.
- Automatic catch-up after restarts or skipped steps.
- Per-character progress.
- Reading existing log content on start.
- Rich text or images in notes.
