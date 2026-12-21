# Notes

Notes shows Markdown notes on the overlay while you play: a build plan, a
leveling checklist, a crafting recipe. Each note panel shows one note, and
you can open as many note panels as you like. In interactive mode, an
editor panel lets you write notes, and add, rename or delete them.

Enable it with its switch in the list of pages in the options.

## Note panels

A note panel shows a note, rendered, with its title in the panel's title. A
note grows up to 400 pixels tall; longer notes scroll in interactive mode.

In interactive mode, a list at the top of the panel chooses the note it
shows, and the × in the panel's title closes the panel. To show another note at the same time, or
a note again after you closed all note panels, click **New note panel** in
the editor (see below): it opens a panel with the note you're editing.

For more room, resize a panel with the diagonal arrow in its menu, see
[Arranging panels](../using-poetk.md#arranging-panels). The note then fills
the panel. Each note panel keeps its own place and size.

Notes are [Markdown](https://commonmark.org/help/): `# ` for a heading,
`**bold**`, `*italic*`, `- ` for a bullet, `1. ` for a numbered list, and so
on.

### Checklists

`- [ ] ` starts an open item of a checklist, and `- [x] ` a done one:

```markdown
- [ ] Get the gem from the Mud Burrow
- [x] Talk to Renly
```

They show as checkboxes. In interactive mode, click an item on a note panel
to tick it or untick it; the note saves right away.

## Writing and managing notes

The *Notes editor* panel shows in interactive mode only. It lists your notes
left of the editor, which shows the Markdown of the selected note. Click a
note to edit it, and drag a note up or down to move it, also in the note
panels' lists. New notes go to the end of the list. What you type shows on
the note panels right away.

Type in *Search notes* above the list to only list the notes whose title or
text contains what you typed. Moving notes is off while the search filters
the list. Below the list, the buttons work on the note in the editor:

| Button                          | What it does                                                     |
| ------------------------------- | ---------------------------------------------------------------- |
| **New** (plus)                  | Adds a note called *Untitled* and opens it in the editor.        |
| **Rename** (T)                  | Asks for a new title. Press Enter or click *Rename* to apply it. |
| **Delete** (bin)                | Deletes the note, after asking. The editor and the note panels that showed it show the next one. |
| **New note panel** (box and plus) | Opens another note panel, showing the note in the editor.      |

Titles can't be empty, can't end with a dot, can't contain any of
`< > : " / \ | ? *`, and must differ from the other notes' titles.

### Saving

Notes save themselves: a second after you stop typing, and right away when
you edit another note or return to passive mode. If a note can't be saved,
the editor says why, and your text stays in the editor.

## Hotkeys

The *Show/hide* hotkey hides all note panels while you play, and shows them
again. It works while you play, even though the game has focus. Hiding works
like the eye button in a panel's menu, which hides only that panel. If some
note panels are hidden and others aren't, the hotkey hides all of them.

To set the hotkey, click its field under *Hotkeys* in the options and press
the keys, such as ++ctrl+f5++: a letter, digit, ++space++ or one of ++f1++
to ++f24++, usually with modifiers. A letter, digit or ++space++ without a
modifier works too, but then the game no longer gets that key while poetk
runs, not even in chat; the field warns about that. Keys that can't be a
hotkey leave the field as it was. The × clears it.

If the hotkey can't be set, for example because another program or poetk's
*Toggle interactive mode* hotkey already uses it, the editor says so.

## Where notes are kept

Each note is a Markdown file named after its title, such as `Act 1.md`, in
the *Notes folder* chosen in the options, or else in
`%APPDATA%\poetk\tools\notes\notes`. You can open, back up or share them like
any other file.

Notes follows changes you make to the folder with other apps, also while
poetk runs: new notes appear at the end of the list, and a note you edited
elsewhere shows its new text, unless it has edits in poetk that weren't saved
yet. Those win, and replace the file when they're saved.

Notes remembers the order of your notes, the note panels and what they show,
and the note in the editor, also across restarts.

## Options

| Option           | Meaning                                                             |
| ---------------- | ------------------------------------------------------------------- |
| **Notes folder** | Where notes are kept. Empty: the `notes` folder in poetk's data.    |

Under *Hotkeys*:

| Hotkey        | Meaning                                       |
| ------------- | --------------------------------------------- |
| **Show/hide** | Hides or shows all note panels while you play. |
