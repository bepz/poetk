# Hotkeys

All hotkeys are set on one page of the options: poetk's own, those of each tool,
and hotkeys you add yourself, for example ++f5++ to go to your hideout.

Open the options and choose *Hotkeys* in the list of pages. The page lists the
hotkeys in groups: *poetk* first, then each tool that has hotkeys, then *Custom
hotkeys*. The *General* page and the page of each tool with hotkeys link to
their group here.

Click a group's heading to fold it, and again to unfold it. A folded group shows
its keys after its name, or how many hotkeys it has if none is set.

## Setting a hotkey

Click a hotkey's field and press the keys, such as ++ctrl+f5++: a letter, digit,
++space++ or one of ++f1++ to ++f24++, usually with modifiers. A letter, digit or
++space++ without a modifier works too, but then the game no longer gets that
key while poetk runs, not even in chat; the field warns about that. Keys that
can't be a hotkey leave the field as it was. The × clears a hotkey that may be
empty, and an arrow at the end of the field brings back a hotkey's default.

While a hotkey field has the focus, all of poetk's hotkeys are paused, so you
can also press one that is already set.

As everywhere in the options, **OK** or **Apply** saves your changes, and
**Cancel** discards them.

## poetk

**Toggle interactive mode** switches between passive and interactive mode, see
[The overlay](using-poetk.md#the-overlay). It is ++ctrl+shift+space++ unless you
change it.

## Custom hotkeys

Add hotkeys that do what an item of a [menu](menus.md) does, without opening a
menu. Each custom hotkey is a row like those of the tools: what it does on the
left, its keys on the right.

- **Add custom hotkey** adds one at the end. Press its keys right away, then
  choose what it does.
- **Delete custom hotkey** (bin), at the end of a row, removes that hotkey.

Click what a hotkey does to edit it: its fields open below the row, and those
of the other hotkeys close. Click it again to close them. Its **Action** is one
of those of a [menu item](menus.md#what-an-item-does):

- **Chat command** sends a text in a chat, like `/hideout` in the local chat.
- **Paste text** pastes a text where you type, like a search in a stash.
- **Open menu** opens one of your menus around the mouse.
- A **hotkey of a tool**, such as *Speedrun Timer › Finish*, does what that
  hotkey does. You can so give it a second key.

The **Label** is what the row shows instead of what the hotkey does. A hotkey
without keys, or without what its action needs, like the text of a chat
command, does nothing.

If the keys are already in use, for example by another program or another
hotkey of poetk, a message below them says so. **OK** then keeps the options
open once, on that hotkey.
