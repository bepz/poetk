# Notes

Notes shows a Markdown note on the overlay while you play: a build plan, a
leveling checklist, a crafting recipe. In interactive mode you switch
between notes, write them, and add, rename or delete them.

Enable it by ticking its box in the list of pages in the options.

## Reading notes

The panel shows the current note, rendered, and its title in the panel's
title. A note grows up to 400 pixels tall; longer notes scroll in
interactive mode. In interactive mode the note always takes the full height,
so the panel keeps its size when you switch to *Edit* and back.

For more room, resize the panel with the diagonal arrow in its menu, see
[Arranging panels](../using-poetk.md#arranging-panels). The note, the editor
and the note list then fill the panel.

Notes are [Markdown](https://commonmark.org/help/): `# ` for a heading,
`**bold**`, `*italic*`, `- ` for a bullet, `1. ` for a numbered list, and so
on.

### Checklists

`- [ ] ` starts an open item of a checklist, and `- [x] ` a done one:

```markdown
- [ ] Get the gem from the Mud Burrow
- [x] Talk to Renly
```

They show as checkboxes. In interactive mode, click an item to tick it or
untick it; the note saves right away.

## Writing and managing notes

In interactive mode, the panel lists your notes left of the current one.
Click a note to show it, and drag a note up or down to move it. New notes go
to the end of the list.

Type in *Search notes* above the list to only list the notes whose title or
text contains what you typed. Moving notes is off while the search filters
the list. Below the list, the buttons work on the current note:

| Button             | What it does                                                         |
| ------------------ | -------------------------------------------------------------------- |
| **New** (plus)     | Adds a note called *Untitled* and opens it for editing.              |
| **Rename** (T)     | Asks for a new title. Press Enter or click *Rename* to apply it.     |
| **Delete** (bin)   | Deletes the note, after asking, and shows the next one.              |
| **Edit** (pencil)  | Switches between the rendered note and its Markdown. Click it again to see the result. |

Titles can't be empty, can't end with a dot, can't contain any of
`< > : " / \ | ? *`, and must differ from the other notes' titles.

### Saving

Notes save themselves: a second after you stop typing, and right away when
you switch notes, turn off *Edit*, or return to passive mode. If a note
can't be saved, the panel says why, and your text stays in the editor.

## Hotkeys

Hotkeys work while you play, even though the game has focus. Set them under
*Hotkeys* in the options:

- *Show/hide* hides the notes while you play, and shows them again. It's the
  same as the eye button in the panel's menu.
- *Next note* and *Previous note* switch notes in the order of the list,
  from the last note back to the first and the other way round.

To set a hotkey, click its field and press the keys, such as
++ctrl+f5++: a letter, digit, ++space++ or one of ++f1++ to ++f24++, usually
with modifiers. A letter, digit or ++space++ without a modifier works too,
but then the game no longer gets that key while poetk runs, not even in
chat; the field warns about that. Keys that can't be a hotkey leave the
field as it was. The × clears it.

If a hotkey can't be set, for example because another program
or poetk's mode toggle already uses it, the panel says so in interactive
mode.

## Where notes are kept

Each note is a Markdown file named after its title, such as `Act 1.md`, in
the *Notes folder* chosen in the options, or else in
`%APPDATA%\poetk\tools\notes\notes`. You can open, back up or share them like
any other file.

Notes follows changes you make to the folder with other apps, also while
poetk runs: new notes appear at the end of the list, and a note you edited
elsewhere shows its new text, unless it has edits in poetk that weren't saved
yet. Those win, and replace the file when they're saved.

Notes remembers the order of your notes and the note it showed last, also
across restarts.

## Options

| Option           | Meaning                                                             |
| ---------------- | ------------------------------------------------------------------- |
| **Notes folder** | Where notes are kept. Empty: the `notes` folder in poetk's data.    |

Under *Hotkeys*:

| Hotkey            | Meaning                                       |
| ----------------- | --------------------------------------------- |
| **Show/hide**     | Hides or shows the notes while you play.      |
| **Next note**     | Switches to the next note.                    |
| **Previous note** | Switches to the previous note.                |
