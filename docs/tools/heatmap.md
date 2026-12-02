# Heatmap

The Heatmap records where your mouse goes and where you click while you
play, and shows it as a heatmap over the game: where your cursor spends its
time, and which spots you click most. Just for fun, or to see how you play.

Enable it by ticking its box in the list of pages in the options.

## Recording

The Heatmap records whenever the game has focus and the overlay is passive,
so it counts only your playing, not clicks on poetk's panels. It keeps
adding up across sessions and restarts until you reset it.

It records:

- **Movement**: every spot the cursor passes, on a grid of 8 by 8 pixels.
  A cursor that stands still counts nothing, so leaving the game idle
  doesn't create a hot spot.
- **Left and right clicks**: where you pressed each button. Holding a
  button counts once.

The panel counts what was recorded so far, for example
*12,345 moves · 678 left clicks · 90 right clicks*.

The recording covers the screen the overlay is on; the cursor on another
monitor isn't recorded. Positions are kept relative to the screen, so after
changing the resolution, the heatmap still lines up.

Clicks are read from Windows. On other systems, only the movement is
recorded.

## Showing the heatmap

Click **Show heatmap** on the panel in interactive mode, or press the
*Show/hide* hotkey. The heatmap then covers the screen, below poetk's
panels, also while you play, and updates every second. The mouse goes
through it to the game.

- **Movement** shows as heat: faint blue where the cursor rarely went, up to
  red where it went most.
- **Left clicks** show as blue dots and **right clicks** as pink dots,
  larger where you clicked more often.

Untick *Movement*, *Left clicks* or *Right clicks* to hide that part.
Whether the heatmap shows, and which parts, is remembered.

## Starting over

**Reset** clears the recording, after asking. The heatmap starts empty and
records from then on.

## Options

Under *Hotkeys*:

| Hotkey        | Meaning                                  |
| ------------- | ---------------------------------------- |
| **Show/hide** | Shows or hides the heatmap over the game. |

## Where the recording is kept

The recording is saved every half minute while it grows, and when you stop
playing, in `%APPDATA%\poetk\tools\heatmap\recording.bin`, a compact file of
a few dozen kilobytes. Saving is safe: a crash while saving keeps the
recording saved before. A file that can't be read is renamed to
`recording.bin.unreadable` instead of being replaced by a new recording.
