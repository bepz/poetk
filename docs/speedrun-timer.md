# Speedrun Timer

The Speedrun Timer times your campaign runs and lists what happened on the
way: the zones you went through and how long you spent in each, your
level-ups, and your deaths.

Enable it on the *Tools* page of the options.

## The timer

The panel shows the run time, large, and below it the latest events of the
run, the oldest at the top. In interactive mode, buttons below the list
control the timer:

| Button                        | What it does                                                    |
| ----------------------------- | --------------------------------------------------------------- |
| **Start** / **Pause** / **Resume** | Starts a run, pauses it, and resumes it. Pauses don't count as run time. |
| **Finish** (flag)             | Ends the run. Its time and events no longer change.             |
| **Reset** (arrow)             | Discards the run, after asking, and gets ready for the next.    |

The time shows tenths of a second, and hours once a run takes longer than an
hour.

### Starting and finishing on their own

By default, the run starts when you enter **The Riverbank**, the first zone
of the campaign, so you can start a new character without touching the
overlay. Choose another zone in *Start zone*, or leave it empty to start by
hand.

In the same way, entering the zone set in *Finish zone* finishes the run,
for example `G_Endgame_Town` for the end of the campaign. It's empty by
default.

Both options take the zone's area id rather than its name, because names
aren't unique. The [Campaign Buddy](campaign-buddy.md#zone-names) lists the
zones by name; its route editor shows a zone's id next to its name where two
zones share one.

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
| **Start zone**     | Area id of the zone that starts the run. Default: `G1_1`.         |
| **Finish zone**    | Area id of the zone that finishes the run.                        |
