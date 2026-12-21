# Clipboard

The Clipboard keeps texts you write often, like chat commands or trade
messages, and writes them into the game for you: press a hotkey, and a
radial menu with your texts opens around the mouse. Click one, and it is
written where the game's cursor is. The menu can also hold the hotkeys of your
other tools, such as *Start/pause* of the Speedrun Timer.

Enable it with its switch in the list of pages in the options, then set
its hotkey under *Hotkeys* on its page.

## Your entries

In interactive mode, the Clipboard's panel lists your entries. An Enter arrow
in front marks texts that send themselves, a clipboard those that are only
written, and a keyboard hotkeys of tools. Click one to edit it below the list:

| Field     | Meaning                                                                    |
| --------- | -------------------------------------------------------------------------- |
| **Label** | Optional. Shown in the menu instead of the text, e.g. *Buy* for a long trade message, or instead of the hotkey's name. |
| **Action** | What the entry does: *Write a text*, or a [hotkey of a tool](#hotkeys-of-your-tools). |
| **Text**  | What is written into the game, such as `/hideout`.                         |
| **Send**  | Press ++enter++ before and after the text: opens the chat, writes the text and sends it. Leave it off to only write the text, e.g. into a stash search. |

**New** (plus) adds an entry, and **Delete** (bin) removes the selected one.
Drag entries up or down to change their order in the list and in the menu.
Changes are saved right away. The panel only shows in interactive mode.

## Hotkeys of your tools

Under *Action*, choose a hotkey of another tool to put it in the menu instead
of a text. The list shows the hotkeys of all tools that are switched on,
grouped by tool. They work without setting a key for them in the options: the
Clipboard doesn't press any key, but has the tool do the same thing.

If you switch the tool off, the entry stays, marked *tool is off* under
*Action* and dimmed in the menu, until you switch the tool on again.

Hotkeys that act on what is under the mouse work too: hold the mouse over an
item, open the menu and click *Open Craft assist* of [Craft assist](craft-assist.md).
The mouse goes back to the item before it is read.

## Writing a text

Press the *Open menu* hotkey while you play. The menu opens around the
mouse, starting with your first entry at the top. Click a text to write it;
a click in the center or outside the ring, or ++esc++, closes the menu
without writing anything.

The Clipboard writes a text by pasting it: it puts the text on the
clipboard, presses ++ctrl+v++, and puts back what was on the clipboard
before. With *Send* on, it presses ++enter++ before and after.

## Options

| Option        | Meaning                                         |
| ------------- | ----------------------------------------------- |
| **Open menu** | The hotkey that opens the menu.                 |
