# Task: Notes

Build the third built-in tool: Markdown notes on the overlay. While playing,
the panel shows the current note rendered; in interactive mode the user
switches, searches, writes and manages notes. Notes are plain `.md` files.

## Decisions

| Topic | Decision |
| ----- | -------- |
| Storage | One `.md` file per note in a notes folder. The file name without `.md` is the note's title. |
| Viewing and editing | Passive mode shows the current note rendered. Interactive mode adds the note list and an *Edit* toggle that swaps the rendered note for a plain-text Markdown editor. |
| Saving | Autosave: shortly after the user stops typing, and when switching notes, leaving the editor, leaving interactive mode or stopping the tool. No Save button. |
| Managing notes | New, Rename, Delete (asks first), and a list to switch notes. |
| Order | The user's own: new notes go to the end, so notes start in creation order, and dragging them in the list reorders them. |
| Checklists | `- [ ]` / `- [x]` render as checkboxes that can be ticked in interactive mode, written back to the Markdown. |
| Search | A filter field narrows the note list by title and content. |
| Hotkeys | Show/hide the panel, next note, previous note. All optional. |
| External changes | Notes edited outside poetk are picked up, unless the note has unsaved changes in poetk. |

## The tool

Entry point `notes`, name *Notes*.

### Options

| Field | Type | Default | Meaning |
| ----- | ---- | ------- | ------- |
| `notes_folder` | `Path \| None` | `None` | Where notes are kept. Empty: `notes/` in the tool's data folder. |
| `max_height` | int, 100–1500 | 400 | The rendered note grows up to this height in pixels, then scrolls in interactive mode. |
| `toggle_hotkey` | `str \| None` | `None` | Shows or hides the panel while playing. |
| `next_hotkey` | `str \| None` | `None` | Switches to the next note in the list. |
| `previous_hotkey` | `str \| None` | `None` | Switches to the previous note. |

### Notes

- A note is `<title>.md` in the notes folder, UTF-8. Other files are ignored.
  The folder is created when the first note is saved.
- The notes are in the user's order, kept in `state.json` as a list of
  titles. A new note goes to the end. Notes the order doesn't list yet, e.g.
  files added outside poetk, go to the end by their file's creation time.
  Renaming keeps a note's place; deleting removes it.
- **New** creates "Untitled", or "Untitled 2" and so on if taken, and opens
  it in the editor.
- **Rename** renames the file. Titles can't be empty, can't contain
  characters Windows forbids in file names (`<>:"/\|?*`), and can't match
  another note's title (case-insensitively, as on Windows). The problem is
  shown next to the title field.
- **Delete** asks first, then deletes the file and switches to the next
  note.
- The current note is remembered in `state.json` in the data folder, also
  across restarts, along with the order. If it is gone, the first note is
  current.
- Without notes, the panel says "No notes yet. Create one in interactive
  mode."

### Panel

Passive mode:

1. The current note, rendered, at most `max_height` tall.

The panel's title is "Notes (<title>)", like the Campaign Buddy names its
route.

Interactive mode adds, above the note:

1. A search field. Typing filters the note list to notes whose title or
   content contains the text, case-insensitively.
2. The note list, a few rows tall, in the user's order. Choosing a note saves
   the current one and shows the chosen one. Dragging a note moves it
   (Qt's internal move in a `QListWidget`). While the search filters the
   list, dragging is off, as only some notes are listed.
3. Buttons: New, Rename, Delete, and Edit (a toggle). Icon buttons like the
   Campaign Buddy's controls.

With Edit on, the rendered note is replaced by a plain-text editor with the
note's Markdown, as tall as the rendered note may be. Turning Edit off, or
leaving interactive mode, saves and shows the rendered note again.

### Saving

- Edits are saved one second after the last keystroke, and right away when
  switching notes, turning Edit off, leaving interactive mode, renaming, or
  stopping the tool.
- A failed write shows a short message on the panel and keeps the edits in
  the editor, so nothing is lost.

### Checklists

- Qt renders GitHub-style task items (`- [ ]`, `- [x]`) as checkboxes.
- In interactive mode, clicking a checkbox in the rendered note toggles it:
  the n-th task item in the rendered note is the n-th task item in the
  Markdown, so the tool flips that one in the source and saves.
- Keep finding and flipping task items a pure function on the Markdown text,
  so it is easy to test.

### External changes

- Watch the notes folder. When files change, refresh the list.
- If the current note changed on disk and has no unsaved edits, reload it.
  If it has unsaved edits, keep them; they overwrite the file on the next
  save.
- If the current note was deleted or renamed outside poetk, switch to the
  first note.

### Hotkeys

- Hotkeys are added with `ToolContext.add_hotkey`, and replaced when their
  options change. One that can't be added is reported on the panel in
  interactive mode, like the Speedrun Timer does.
- The show/hide hotkey toggles whether the panel shows in passive mode, the
  same setting as *Hide in passive mode* in the panel menu (see
  [Framework changes](#framework-changes)).
- Next/previous follow the user's order, wrap around at the ends, and use
  all notes, not the search results.

## Framework changes

Two separate commits in the root package, before the tool.

1. **Hiding panels.** Tools can't hide their panel yet. Add
   `ToolContext.is_hidden_when_passive(panel)` and
   `ToolContext.set_hidden_when_passive(panel, hidden)`, using the overlay's
   existing methods, so the change is remembered like one made in the panel
   menu. Document it in `docs/writing-tools.md`.
2. **Markdown view.** The Campaign Buddy's `MarkdownView` (a `QTextBrowser`
   that shows Markdown like a label: no frame, no scrolling, as tall as its
   text) moves to `poetk.widgets`, so the Notes tool can use it too. Its
   width becomes a parameter, and it gets an optional maximum height above
   which it scrolls. The Campaign Buddy imports it from there; nothing else
   changes for it.

## Package

```text
tools/notes/
  pyproject.toml          poetk-notes, one entry point
  README.md
  src/poetk_notes/
    __init__.py
    notes.py              the notes folder and their order: list, read, write, rename, delete, search; no Qt
    checklist.py          finding and toggling task items; no Qt
    panel.py              the panel's widgets
    tool.py               the Notes tool
    icons/
  tests/
```

The module split is a suggestion; follow the codebase's patterns. The
package skeleton exists already (`pyproject.toml`, README, empty
`__init__.py`) and is in the root `dev` dependency group. Still to do: the
entry point, and `poetk_notes` in `[tool.coverage.run] source` once it has
code.

```toml
[project.entry-points."poetk.tools"]
notes = "poetk_notes.tool:Notes"
```

## Documentation

- New user docs page `docs/tools/notes.md`, in the *Built-in tools* section
  and its overview table: viewing and editing, managing and searching notes,
  ordering, checklists, autosave, where notes are kept, hotkeys, options.
- `docs/writing-tools.md`: hiding panels, and `MarkdownView` in the widgets
  mention.

## Testing

All checks from `AGENTS.md` must pass, with 100% coverage. Cover at least:

- Notes folder: listing, new titles, rename rules (empty, forbidden
  characters, duplicates), delete, search by title and content, missing
  folder.
- Order: new notes at the end, moving, renaming and deleting keep it right,
  unknown files at the end by creation time, saved and restored.
- Checklists: finding task items, toggling the n-th, items in nested lists,
  text that only looks like a task item (e.g. in code blocks, if Qt doesn't
  render it as one).
- Tool: passive and interactive layouts, switching notes, autosave timing
  and triggers, failed writes, current note remembered, external changes,
  hotkeys, the empty state.
- Framework: hiding panels through the context; `MarkdownView` width,
  height and scrolling.

## Order of work

One commit per step, straight to `main`:

1. `feat(tool): let tools hide their panels in passive mode`.
2. `refactor(widgets): share the markdown view`.
3. `feat(notes): show and edit markdown notes`: notes folder, panel,
   editor, autosave, managing notes, remembered current note.
4. `feat(notes): order notes by drag and drop`.
5. `feat(notes): tick checklists on the overlay`.
6. `feat(notes): search notes`.
7. `feat(notes): follow changes made outside poetk`.
8. `feat(notes): switch and show notes with hotkeys`.
9. User docs along with each step, then remove this file.
