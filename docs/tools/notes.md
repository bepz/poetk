# Notes

Notes shows a Markdown note on the overlay while you play: a build plan, a
leveling checklist, a crafting recipe. In interactive mode you switch
between notes, write them, and add, rename or delete them.

Enable it on the *Tools* page of the options.

## Reading notes

The panel shows the current note, rendered, and its title in the panel's
title. A note grows up to the *Max height* set in the options; longer notes
scroll in interactive mode.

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

In interactive mode, the panel lists your notes above the current one.
Click a note to show it, and drag a note up or down to move it. New notes go
to the end of the list.

Type in *Search notes* above the list to only list the notes whose title or
text contains what you typed. Moving notes is off while the search filters
the list. Below the list:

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
| **Max height**   | How tall a note grows, in pixels, before it scrolls. Default: 400.  |
