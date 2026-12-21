# Campaign Guide

The Campaign Guide follows you through the campaign along a route you wrote,
and shows the notes for where you are: what to do in this zone, which zones
come next, and what to do when your character reaches a level.

Enable it with its switch in the list of pages in the options. It comes
with an editor for routes, right on the overlay.

The Campaign Guide doesn't come with notes. Routes are yours: write the one
that fits how you play.

## Routes

A route is a list of **steps**, grouped into **sections** such as acts. Each
step belongs to a zone and holds your notes for it. A route can also have
**level notes**, for things to do when your character reaches a level.

```json
{
  "name": "League start",
  "sections": [
    {
      "name": "Act 1",
      "steps": [
        { "zone": "G1_2", "notes": "Find the **Mud Burrow** entrance" },
        { "zone": "G1_3", "notes": "- Kill the Devourer\n- Take its gem" },
        {
          "zone": "G1_2",
          "title": "Clearfell, again",
          "notes": "Go on to The Grelwood"
        }
      ]
    }
  ],
  "levels": [
    { "level": 12, "notes": "Swap to *Lightning Arrow*" }
  ]
}
```

| Field              | Meaning                                                        |
| ------------------ | -------------------------------------------------------------- |
| `name`             | The route's name.                                              |
| `sections`         | Groups of steps, in order. Name them as you like.              |
| `steps[].zone`     | The zone's area id, such as `G1_2` for Clearfell.              |
| `steps[].title`    | Optional. Shown instead of the zone's name.                    |
| `steps[].notes`    | Your notes for the step, in Markdown.                          |
| `levels[].level`   | The character level, from 1 to 100. Each level once.           |
| `levels[].notes`   | Your notes for that level, in Markdown.                        |

Notes are [Markdown](https://commonmark.org/help/): `**bold**`, `*italic*`,
`- ` for a bullet, `1. ` for a numbered list, and so on. Lines only break where
a list item starts or after an empty line, so put each note on its own `- `
line. Routes from before notes were Markdown have a list of notes, like
`["Kill the Devourer", "Take its gem"]`; they still work, with each note as a
bullet.

Zones are identified by their area id rather than their name, because names
aren't unique: Arastas, for example, has the ids `G4_8a` and `G4_8b`, one for
each time the story brings you there. The editor picks zones by name, so you
rarely need the ids yourself.

The easiest way to write a route is the editor. Route files are plain JSON,
though, so you can also write and share them by hand.

## Following the route

Choose your route file on the *Campaign Guide* page of the options. The
panel's title then names the route, and the panel shows:

- a warning if the zone gives less experience, see [XP warning](#xp-warning),
- where you are, as *section / step*,
- the step's notes,
- the next steps, as many as set in *Upcoming steps*, with a house before
  the towns,
- the level notes for the levels your character has reached.

The route moves on when you enter **the zone of the next step**, and only
then. Going to town, your hideout, a trial, or any zone that isn't next
leaves the route where it is. That's why a zone you visit twice, like
Clearfell in the example above, is simply two steps: the route reaches the
second one when you come back to Clearfell after Mud Burrow.

The Campaign Guide remembers the current step, also across restarts. Choosing
another route file starts that route at its first step.

### A new character

Every new character starts in The Riverbank, and no character can go back
there. So when you enter The Riverbank, the Campaign Guide starts over: the
route goes back to its first step, it forgets your character's level, and
level notes you dismissed show again. Entering The Riverbank again, e.g.
after dying there, changes nothing.

### Correcting the step

poetk only sees what happens while it runs. If you changed zones while poetk
wasn't running, or skipped a step, the route waits at the old step. In
interactive mode, the panel has controls to fix that:

- The **arrows** on either side of the list of steps move one step.
- The **list of steps**, grouped by section, jumps to any step.
- The **arrow to a bar** (*Start over*) goes back to the first step, like a
  new character does.

Next to them, the **pencil** (*Edit route*) opens the editor.

To move a step while you play, without switching modes, set the *Next step*
and *Previous step* hotkeys on the [*Hotkeys*](../hotkeys.md) page of the options.

### Level notes

When your character levels up, the panel shows the notes for the levels
reached so far, lowest first, each under its level. So a note isn't missed
when you gain several levels at once. The notes stay until you click
**Dismiss level notes** in interactive mode, or press the *Dismiss level
notes* hotkey, which hides all notes shown. Notes for higher levels show
when your character reaches them.

The game reports level-ups of everyone in your area, party members included.
Enter your character's name in the *Character* option to only count yours.

### XP warning

A character gets full experience only in zones whose area level is close to
its own level: within 3 levels, and one level more for every 16 levels of
the character. Outside that range, monsters give less experience, whether
the zone is above or below your level.

When you enter such a zone, the panel warns you, e.g. *Area level 9, 4 above
yours: less XP*. It stays until you leave the zone or level up into the
range. Towns and areas outside the campaign, like your hideout, never warn.
Turn it off with the *XP warning* option.

## The editor

Click the **pencil** (*Edit route*) on the Campaign Guide's panel in
interactive mode. The editor opens next to it with the route you follow, or a
new one if you haven't chosen a route yet. It closes with the × in its
title; unsaved changes are kept until you open it again. In passive mode it is hidden, and
it comes back when you return to interactive mode.

- **New**, **Open…**, **Save** and **Save as…** work on route files. While
  the route differs from its file, the file name shows a `*` and **Save** is
  available; undoing a change removes them again. To follow a route saved
  under a new name, choose it in the options.
- The **Steps** tab lists sections and their steps. Add, remove and move
  them with the buttons above the list; a step moved past the start or end
  of its section moves into the neighbouring section.
- Selecting a **step** shows its zone, title and notes. Pick the zone from
  the list, grouped by act, with each zone's area level on the right and a
  house marking the towns; type the first letters of a zone's name to jump
  to it. Write the notes in Markdown.
- The **preview** shows how the Campaign Guide's panel will look at the
  selected step, with the notes rendered.
- The **Level notes** tab lists the level notes by level.

The Campaign Guide picks up a saved route right away, so you can adjust your
notes while you play.

## Options

| Option                  | Meaning                                                      |
| ----------------------- | ------------------------------------------------------------ |
| **Route file**          | The route to follow.                                         |
| **Upcoming steps**      | How many of the following steps to list, from 0 to 10.       |
| **Character**           | Only this character's level-ups count. Leave it empty to count every level-up in your area, party members' included. |
| **XP warning**          | Warn when the zone gives less experience. On by default.     |

On the [*Hotkeys*](../hotkeys.md) page, under *Campaign Guide*:

| Hotkey                  | Meaning                                                      |
| ----------------------- | ------------------------------------------------------------ |
| **Next step**           | Moves on to the next step.                                   |
| **Previous step**       | Goes back to the previous step.                              |
| **Dismiss level notes** | Hides the level notes shown.                                 |

If a hotkey is already in use, the panel says so below the notes.

## Zone names

A step whose zone the list of campaign zones doesn't know shows its area id
instead.
