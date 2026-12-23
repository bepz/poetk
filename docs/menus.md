# Menus

Make your own menus for what you do often: send chat commands, paste texts, or
use your tools' hotkeys. Press a menu's hotkey while you play, and it opens as a
ring around the mouse. Click an item, and the menu does it.

To send a chat command or paste a text with a key of its own, without a menu,
add a [text hotkey](hotkeys.md#text-hotkeys) on the Hotkeys page.

## Making a menu

Open the options and choose *Menus* in the list of pages. The list on that page
shows your menus:

- **New radial menu** (plus) adds one.
- **Delete menu** (bin) removes the selected one. Items of other menus that open
  it stay, marked *Deleted menu* and dimmed in the game, until you change them.

Each menu has:

| Field      | Meaning                                                                    |
| ---------- | -------------------------------------------------------------------------- |
| **Name**   | What the menu is called in the options, and by items that open it.         |
| **Hotkey** | Opens the menu around the mouse, even while you play. Leave it empty for a menu that only [another menu](#menus-in-menus) opens. If the hotkey is already in use, a message below says so. |

Below, the menu lists its items. **New item** (plus) adds one, and **Delete
item** (bin) removes the selected one. Drag items to change their order: the
first is at the top of the ring, and the others follow clockwise.

As everywhere in the options, **OK** or **Apply** saves your changes, and
**Cancel** discards them.

## What an item does

Click an item to edit it. Its **Label** is what the menu shows; without one, it
shows what the item does, like the start of its text. Its **Action** is one of
these:

### Chat command

Opens the game's chat, writes the text and sends it. Choose the **Chat** it goes
to:

| Chat        | Who reads it                                                  |
| ----------- | ------------------------------------------------------------- |
| **Local**   | Everyone in your area.                                        |
| **Global**  | Your global chat channel.                                     |
| **Trade**   | Your trade chat channel.                                      |
| **Party**   | Your party.                                                   |
| **Guild**   | Your guild.                                                   |
| **Whisper** | The character you enter in the field **To**.                  |

You don't need to write the sign that the game uses for a chat, such as `#`:
poetk adds it. Commands that start with a slash, like `/hideout`, do the same
whichever chat you choose, and nobody else sees them.

### Paste text

Pastes the text into the field that has the focus in the game, such as the search
of your stash. It presses nothing else.

### Open menu

Shows another one of your menus, see [Menus in menus](#menus-in-menus).

### Hotkeys of your tools

Below a line, the list has the hotkeys of all tools that are switched on, grouped
by tool, such as *Start/pause* of the [Speedrun Timer](tools/speedrun-timer.md).
Once chosen, a hotkey shows after the name of its tool, as in *Speedrun Timer ›
Start/pause*.
They work without setting a key for them in the options: poetk doesn't press any
key, but has the tool do the same thing.

If you switch the tool off, the item stays, marked *tool is off* under *Action*
and dimmed in the menu, until you switch the tool on again.

Hotkeys that act on what is under the mouse work too: hold the mouse over an
item, open the menu and click *Open Craft assist* of
[Craft assist](tools/craft-assist.md). The mouse goes back to the item before it
is read.

## Menus in menus

With *Open menu*, an item leads to another menu, for example from a main menu to
one for trading. It shows in the same place, and a click in the center goes back.
Menus can also lead back to each other.

## While you play

The menu opens around the mouse, with the first item at the top. A `›` marks items
that open another menu. A click in the center or outside the ring, or ++esc++,
closes the menu without doing anything. Items that aren't filled in yet, like a
chat command without a text, don't show.

To write a text, poetk puts it on the clipboard, pastes it with ++ctrl+v++, and
puts back what was on the clipboard before.

## If you used the Clipboard

Up to version 0.13, the Clipboard was a tool of its own, with one menu. The first
time you start a newer poetk, it turns your entries into a menu called
*Clipboard* that opens with the same hotkey. Texts with *Send* on are now chat
commands, all others are pasted.
