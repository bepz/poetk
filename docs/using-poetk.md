# Using poetk

## The overlay

poetk shows its overlay above the game whenever the game window is in front.
When you switch to another window, the overlay disappears, and it comes back
when you return to the game. With several monitors, the overlay covers the
one the game is on, and it follows changes of that monitor's resolution.

The overlay has two modes:

Passive mode
:   The default. The overlay shows the tools' panels, but every click and key
    press goes to the game, as if the overlay weren't there. To get less in
    the way, the panels drop their gold border, keeping only its corners, and
    their titles fade a little. They keep their size and place.

Interactive mode
:   Press ++ctrl+shift+space++ to switch. The game is darkened, and you can
    use the overlay: move panels, open their menus, and change options. Press
    the shortcut again, or click anywhere outside the panels, to return to
    passive mode. The game then has the focus again, so your next click
    goes to it.

You can change the shortcut in the options. poetk also returns to passive
mode when the game loses focus.

The first time you switch to the game after starting poetk, a banner at the
top of the screen says that poetk is ready, and which shortcut opens the
overlay. If poetk found problems on startup, such as a missing client log,
the banner lists them too, and stays a little longer. It fades out by
itself, and your clicks go through to the game meanwhile. Turn it off with
*Startup notification* in the options.

## Arranging panels

In interactive mode:

- **Move a panel** by dragging its title. poetk remembers where you put it,
  also across restarts.
- **Minimize a panel** with the line button at the right of its title. It
  then disappears in both modes, and a button for it appears in the icon
  bar next to the cogwheel, with the panel's icon or the first letters of
  its title, such as *NE* for *Notes editor*. Click that button to bring
  the panel back. poetk remembers minimized panels, also across restarts.
- **Close a panel** with the × at the right of its title, if it has one.
  Only panels you can open again have it, such as the options, the Route
  editor and note panels.
- **Hover over a panel** to show its menu next to it:
    - The eye button hides the panel in passive mode, or shows it again. In
      interactive mode, hidden panels are shown faded, so you can find them.
      Panels that only open on demand, like the options, are hidden in
      passive mode anyway and have no eye button. They come back when you
      return to interactive mode, until you close them.
    - The gear button opens the options on the page of the panel's tool.
      Tools without options have no gear button.
    - The arrow button moves the panel back to its automatic place, at its
      automatic size.
    - The diagonal arrow at the bottom, next to the panel's bottom corner,
      resizes the panel while you drag it. A panel can't get smaller than
      its content needs. poetk remembers the size, also across restarts.
- **Reset all panels** with *Reset panel positions* on the *General* page of
  the options. This also gives them their automatic size again, and puts
  the icon bar back in its corner.

## The icon bar

In interactive mode, the icon bar holds the cogwheel, which opens the
options, and the buttons of minimized panels. It starts in the top right
corner and grows to the left as you minimize panels.

- **Move the bar** by dragging the dotted grip next to the cogwheel. The
  cogwheel stays where you drop it, also when buttons come and go.
- **Hover over the bar** to show its menu, past the bar's far end:
    - The circular arrow turns the bar, so that it grows down, to the
      right, up, or to the left again from the cogwheel. Each click turns
      it once more.
    - The back arrow puts the bar back in the top right corner, growing to
      the left.

The options open next to the cogwheel, on the side with room, unless you
moved them yourself. poetk remembers where you put the bar and how you
turned it, also across restarts.

## Radial menus

A radial menu is a ring of choices around the mouse, usually opened with a
hotkey, also while you play. You can make your own, see [Menus](menus.md), and
some tools have one. Click a choice to pick it; the
mouse then goes back to where it was when the menu opened. Choices with a `›`
open more choices; the center then goes back. A click in the center or outside
the ring, or ++esc++, closes the menu without a choice, and the game gets the
focus back.

## Options

Click the cogwheel in the [icon bar](#the-icon-bar), in the top right
corner of the overlay unless you moved it, in interactive mode. The options open on the overlay, with a list of pages on the left:

General
:   poetk's own options:

    | Option                   | Meaning                                                                    |
    | ------------------------ | -------------------------------------------------------------------------- |
    | **League**               | The league you play in, for every tool where it matters, such as [Economy](tools/economy.md) and [Craft assist](tools/craft-assist.md). By default, it is the one marked *(current)*: the softcore challenge league while one runs. It changes to the next league once you update poetk after that started. |
    | **Client log path**      | Where the game's `Client.txt` is. Leave it empty to detect it automatically; the empty field shows the file found, or that none was. |
    | **Background opacity in passive mode** | How opaque the panels' backgrounds are while you play, from 0% (none) to 100% (solid). Text and icons always show in full; below 50%, the text gets a dark shadow to stay readable over the game. |
    | **Background opacity in interactive mode** | The same while you use the overlay, also on a temporary panel like that of [Craft assist](tools/craft-assist.md). The options always have a solid background. |
    | **Theme**                | The overlay's colors: *Gold*, *Crimson*, *Azure*, *Jade* or *Ash*, each a tile with a small panel in its colors. The theme you choose shows right away; **Cancel** goes back to the saved one. Windows' light or dark mode and its accent color don't change poetk's look. |
    | **Startup notification** | Show a banner when you switch to the game the first time, see [The overlay](#the-overlay). |
    | **Start with Windows**   | Start poetk when you sign in to Windows. Off by default. Works for installed and portable poetk; a portable one you moved is found again the next time you start it. Uninstalling poetk turns it off. Grayed out when you run poetk from source. |
    | **Check for updates**    | Look for new poetk releases on GitHub and offer to install them, see [Updates](#updates). |
    | **Check interval (minutes)** | How long poetk waits between two looks for a new release, from 5 to 1440 minutes. Below it, **Check now** looks right away. |

    Its hotkey, *Toggle interactive mode*, is on the *Hotkeys* page.

Menus
:   Your own menus for the game, see [Menus](menus.md).

Hotkeys
:   The hotkeys of poetk and every tool, and your own, see
    [Hotkeys](hotkeys.md).

One page per tool
:   The options of each installed tool. Its hotkeys are on the *Hotkeys*
    page, which the tool's page links to. The switch behind a tool's name
    enables or disables it: switch it on to run the tool, off to stop it.
    Names of disabled tools are dimmed, but you can still set their options.

About
:   The version of poetk, its license, and the software it uses.

Drag the line beside the list of pages to make the list wider or narrower.
Names that don't fit end with "…". poetk remembers the width, also across
restarts, and *Reset panel positions* makes the list fit its names again.

**OK** saves your changes and closes the options, **Apply** saves them and
keeps the options open, and **Cancel** discards them.

## Updates

poetk looks for a new release on GitHub when it starts, and then every
hour while it runs; set how often with *Check interval* in the options.
When there is one, the next time you switch to interactive mode, it covers
the whole overlay with what's new in the release. Your panels come back
once you choose:

- **Update and restart** downloads the new version and shows how far it
  got. Then poetk closes, the new version replaces it in the background,
  and poetk starts again. Your options, panel layout and the tools' data
  stay as they are.
- **Later** brings your panels back. poetk offers the release again when it
  looks the next time.
- **Skip this version** doesn't offer this version again, only newer ones.

Until you choose, the offer shows each time you switch to interactive mode.
Passive mode stays as it is, so it never gets in the way of playing.

To look right away, choose *Check for updates* in the menu of poetk's tray
icon, or click **Check now** below *Check interval* in the options. Either
tells you what it found, and offers a new release like above, even one you
skipped. Once poetk found a release, the tray menu's entry says *Update to
poetk* and the version: choose it to update without opening the overlay.

To stop looking regularly, untick *Check for updates* in the options. You
can still look yourself.

### Smart App Control

Windows 11's Smart App Control blocks programs it doesn't trust, and poetk
isn't signed yet. While it is on, the update screen warns that it may block
the update. If Windows doesn't let the update start, poetk says so and keeps
running as it is, with the release still offered. If it blocks the new
poetk once installed, poetk doesn't start again.

To update anyway, turn Smart App Control off in *Windows Security*, under
*App & browser control*, then update. Windows can't turn it back on
afterwards without reinstalling Windows.

Only poetk installed with `poetk-win-Setup.exe` or unzipped from
`poetk-win-Portable.zip` updates itself. poetk 0.2.0 and older came as a zip
that can't: download one of the two once, see [Getting started](index.md#getting-started).
Run from source, poetk doesn't look for releases either: *Check for
updates* in the tray menu, **Check now** and the update options are grayed
out. The options keep their saved values.

## Closing poetk

Right-click the poetk icon in the system tray and choose *Quit poetk*.
Windows may hide new tray icons behind the arrow next to the clock.

poetk runs only once at a time. If you start it while it runs, it only
tells you so.

## Where poetk keeps its files

| File                              | Contents                                         |
| --------------------------------- | ------------------------------------------------ |
| `%APPDATA%\poetk\config.json`     | The options of poetk and all tools, and your menus and hotkeys. |
| `%APPDATA%\poetk\layout.json`     | Where you moved panels and the icon bar, and which panels you hid. |
| `%APPDATA%\poetk\updates.json`    | The version you chose to skip, if any.           |
| `%APPDATA%\poetk\poetk.lock`      | Shows that poetk runs, so that it doesn't start twice. |
| `%APPDATA%\poetk\poetk.log`       | What poetk did, and errors. Starts over at 1 MB; the two before are kept as `poetk.log.1` and `.2`. |

If the saved options become invalid, for example after you edited
`config.json` by hand or a tool changed its options, poetk tells you on
startup with a notification, and in the banner over the game. The affected
page in the options lists the invalid values and offers to fix them: keep
the valid values and reset only the invalid ones, or reset all of them to
their defaults. poetk makes a backup next to the file before it changes
anything.

Until then, a tool with invalid options doesn't start. If poetk's own options
are invalid, it uses the valid ones and the defaults for the rest.

## Troubleshooting

**The tools don't react to the game.**
poetk didn't find the game's client log: the empty *Client log path* in the
options says *Not found*. poetk looks in the default Steam
library and the standalone install folder. If you installed the game
elsewhere, for example in another Steam library, set *Client log path* to
the `logs\Client.txt` file in the game folder.

**The overlay doesn't appear above the game.**
The overlay can only appear above the game in windowed or borderless
fullscreen mode. Exclusive fullscreen hides every other window.

**The shortcut does nothing.**
Another program may already use ++ctrl+shift+space++. Choose a different
*Toggle interactive mode* hotkey on the *Hotkeys* page of the options.

**Something else goes wrong.**
Look into `%APPDATA%\poetk\poetk.log`: poetk writes its errors there, also
when it runs without a console window.
