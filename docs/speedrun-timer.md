# Speedrun Timer

The Speedrun Timer times your campaign runs and lists what happened on the
way: the zones you went through and how long you spent in each, your
level-ups, and your deaths. It saves runs to files, to keep them or to share
them, and compares your run with a saved one zone by zone.

Enable it on the *Tools* page of the options.

## The timer

The panel shows the run time, large, and below it the latest events of the
run, the oldest at the top. In interactive mode, buttons below the list
control the timer:

| Button                        | What it does                                                    |
| ----------------------------- | --------------------------------------------------------------- |
| **Start** / **Pause** / **Resume** | Starts a run, pauses it, and resumes it. Pauses don't count as run time. |
| **Finish** (flag)             | Ends the run. Its time and events no longer change.             |
| **Reset** (arrow)             | Discards the run and gets ready for the next. Asks first if the run changed since you saved it. |
| **Save** (disk)               | Saves the run to a file. See [Saving runs](#saving-runs).       |

The time shows tenths of a second, and hours once a run takes longer than an
hour.

### Hotkeys

To control the timer without switching to interactive mode, set hotkeys in
the options: *Start/pause hotkey* starts, pauses and resumes the run, and
*Finish hotkey* finishes it. They work while you play, even though the game
has focus. A hotkey is modifiers plus a letter, digit, `Space`, or `F1` to
`F24`, such as `Ctrl+F1`.

If a hotkey can't be set, for example because another program or poetk's
mode toggle already uses it, the panel says so in interactive mode.

### Starting and finishing on their own

By default, the run starts when you enter **The Riverbank**, the first zone
of the campaign, so you can start a new character without touching the
overlay. Choose another zone in *Start zone*, or *None* to start by hand.

In the same way, entering the zone chosen in *Finish zone* finishes the run,
for example the endgame town at the end of the campaign. It's *None* by
default.

Both options list the zones by name, grouped by act. A few zones share a
name, like Arastas, which the story brings you to twice; those show their
area id as well, such as *Arastas (G4_8a)*.

## Events

| Event     | Shows                                                               |
| --------- | ------------------------------------------------------------------- |
| Zone      | When you entered it, its name, and how long you stayed.             |
| Level-up  | When you reached the level, and the level.                          |
| Death     | When you died.                                                      |

The time on the left is the run time when it happened. The time spent in
the zone you're in grows while the run is running.

Events only count while the run is running: zones you enter while it's
paused, for example, aren't listed. *Visible events* sets how many of the
latest events the panel lists.

The game reports level-ups and deaths of everyone in your area, party
members included. Enter your character's name in the *Character* option to
only count yours. Otherwise, level-ups and deaths name the character as
soon as more than one character is part of the run.

## Saving runs

**Save** writes the run to a file, also while it's still running. If exactly
one character leveled up during the run, the file is named after them and
the start of the run, like `Exile_2026-12-12_18-03-12.json`, and saved
without asking. If no character leveled up yet, or several did because you
played in a party, poetk asks where to save the run.

Runs go into the *Runs folder* chosen in the options, or else into
`%APPDATA%\poetk\tools\speedrun-timer\runs`. Saving the same run again replaces its
file. The panel says where it saved the run, or why it couldn't.

Run files are JSON:

```json
{
  "started_at": "2026-12-12T18:03:12",
  "time": 5025.4,
  "finished": true,
  "characters": ["Exile"],
  "events": [
    { "type": "area", "time": 0.0, "logged_at": "2026-12-12T18:03:12", "area_id": "G1_1", "name": "The Riverbank", "duration": 95.2 },
    { "type": "level", "time": 40.1, "logged_at": "2026-12-12T18:03:52", "character": "Exile", "level": 2 },
    { "type": "death", "time": 61.8, "logged_at": "2026-12-12T18:04:14", "character": "Exile" }
  ]
}
```

| Field          | Meaning                                                                 |
| -------------- | ----------------------------------------------------------------------- |
| `started_at`   | When the run started.                                                   |
| `time`         | The run time in seconds, without pauses.                                |
| `finished`     | Whether the run was finished.                                           |
| `characters`   | The characters who leveled up during the run.                           |
| `events[].type` | `area` for a zone, `level` for a level-up, `death` for a death.        |
| `events[].time` | The run time in seconds when it happened.                              |
| `events[].logged_at` | When the game logged it.                                          |
| `area_id`, `name`, `duration` | The zone's area id and name, and the seconds you stayed. `duration` is `null` for the zone you're in, and for the zone that finished the run. |
| `character`, `level` | Who leveled up or died, and the level reached.                    |

## Comparing with a saved run

Choose a saved run in *Compare with*, such as your best one, and the timer
compares your run with it zone by zone: how much sooner or later you entered
each zone for the first time.

- Under the run time, the panel shows the difference at the latest zone both
  runs entered, like **-0:12 at Mud Burrow**: green when you're ahead, red
  when you're behind, and grey `0:00` when you're within a second.
- In the list, the first visit to each zone shows its difference on the
  right.

Zones only one of the runs entered have no difference. Before the run
reaches a zone the saved run entered, the panel names the run you compare
with. If the file can't be read, it says why instead.

## Closing poetk

poetk only sees what happens while it runs. The Speedrun Timer remembers the
run, also across restarts, but a run that was running when poetk closed
comes back **paused**: poetk can't know what happened in between. Resume it
when you're back in the game.

## Options

| Option             | Meaning                                                           |
| ------------------ | ----------------------------------------------------------------- |
| **Visible events** | How many of the latest events to list, up to 50.                  |
| **Character**      | Only this character's level-ups and deaths count.                 |
| **Start zone**     | The zone that starts the run. Default: The Riverbank.             |
| **Finish zone**    | The zone that finishes the run.                                   |
| **Runs folder**    | Where runs are saved. Empty: the `runs` folder in poetk's data.   |
| **Compare with**   | A saved run to compare with, zone by zone.                        |
| **Start/pause hotkey** | Starts, pauses and resumes the run from anywhere.             |
| **Finish hotkey**  | Finishes the run from anywhere.                                   |
