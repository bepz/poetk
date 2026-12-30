# Changelog

All notable changes to poetk and its built-in tools. Versions follow
[Semantic Versioning](https://semver.org/): until 1.0.0, a breaking change
raises the minor version, e.g. from 0.1.x to 0.2.0.

## 0.20.1 (2026-12-30)

### Fixes

- **App:** Collect garbage in the main thread only
- **Economy:** Show when more are listed than poe.ninja counted

## 0.20.0 (2026-12-30)

### Features

- **Client Log:** Let tools read events from before they started
- **Craft Assist:** Remove the explanatory texts
- **Economy:** Search the prices of unique items and tablets
- **Game Data:** Add the pictures of unique items and tablets
- **Options:** Resize the list of pages by dragging its divider
- **Tool:** Let tools write in the game's chat
- **Whispers:** Add a tool that shows whispers as conversations
- **Whispers:** Group all conversations by day and show search matches
- **Whispers:** Put the names of items in brackets

### Fixes

- **Game Data:** Add the mods that only the genesis tree adds
- **Notes:** Keep the editor minimized across restarts
- **Options:** Show the longest name in full in the list of pages
- **Prices:** Tell poe.ninja whom to contact again

## 0.19.0 (2026-12-27)

### Features

- **Craft Assist:** Allow a second crafted mod with Astrid's Creativity

### Fixes

- **Craft Assist:** Read mods that are both fractured and crafted

<details>
<summary>Maintenance (2)</summary>

- **Craft Assist:** Cover the essence of the breach on fractured items
- **Craft Assist:** Cover a bow with two crafted mods

</details>

## 0.18.0 (2026-12-25)

### Features

- **Game Data:** Add the mods that warping runes allow

## 0.17.0 (2026-12-25)

### Features

- **App:** Bring jetbrains mono instead of inter
- **App:** Match the startup banner and update screen to the new look
- **Overlay:** Give panels and the icon bar the look of an old tome
- **Radial Menu:** Give the ring a gold rim and a medallion center
- **Theme:** Use diamond checkboxes and warmer gold

### Fixes

- **App:** Redraw the icons of the hotkeys page when the theme changes
- **Widgets:** Fit the marks of list items beside markdown text

## 0.16.1 (2026-12-24)

### Fixes

- **Game Data:** Give 3x greater exalted orb no gem level

## 0.16.0 (2026-12-24)

### Features

- **Game Data:** Update to 1.0.1
- **Runic Remnant:** Show the highest price on a gold tab

### Fixes

- **poetk:** Grab the screen without making the cursor flicker

### Performance

- **Runic Remnant:** Find the book by its border, at its fixed place

## 0.15.0 (2026-12-24)

> [!WARNING]
> This release has 2 breaking changes. Read what to do about them before you update.

### Breaking changes

- **Options: Turn custom hotkeys into text hotkeys**\
Saved custom hotkeys that ran a tool's action or opened a menu are dropped. Set the tool's hotkey in its group, or the menu's hotkey on the Menus page, instead.

- **Tools: Drop the hotkeys that only repeat a button**\
Keys set for these hotkeys do nothing anymore, and menu items that used them are grayed out. Remove those items from your menus.

### Features

- **Game Data:** Add the runeshape combinations and their rune pictures
- **Options:** Turn custom hotkeys into text hotkeys *(breaking)*
- **Options:** Hide the hotkeys of tools that are switched off
- **Options:** Let tools bring their own option editors
- **Options:** Let option editors be a section of their own
- **Prices:** Share poe.ninja's prices between the tools
- **Prices:** Offer the amounts of a price with their currencies
- **Runic Remnant:** Add the runic remnant calculator
- **Runic Remnant:** Show prices on steady tabs at the book's edge
- **Runic Remnant:** Let players set their own prices of combinations
- **Runic Remnant:** Rename the tool to Runic Remnant Checker
- **Runic Remnant:** Edit custom values in a table
- **Timer:** Let tools change how long a timer waits
- **Tool:** Let tools read the screen with grab_screen
- **Tools:** Drop the hotkeys that only repeat a button *(breaking)*

### Fixes

- **Options:** Fit the list of pages to the longest name
- **Runic Remnant:** Try other sizes when the book shows no combination

### Performance

- **Runic Remnant:** Read only where the book's runes are once found

## 0.14.1 (2026-12-22)

<details>
<summary>Maintenance (1)</summary>

- **Widgets:** Count only exact accent pixels in grouped lists

</details>

## 0.14.0 (2026-12-22)

### Features

- **Craft Assist:** Show an item again as the player left it
- **Menus:** Make your own radial menus in the options
- **Menus:** Set the tools' hotkeys apart in the list of actions
- **Menus:** Draw menus as choices around a point
- **Options:** Set all hotkeys on one page, and add your own
- **Options:** Fold the groups of hotkeys, and call yours custom
- **Options:** List custom hotkeys in rows like the tools' hotkeys
- **Overlay:** Draw scroll bars as a gold bar on a thin line
- **Radial Menu:** Look up sub-items when they show
- **Updates:** Say when smart app control may block an update

### Fixes

- **Craft Assist:** Stop writing the text of read items to the log
- **Options:** Give the bin of a custom hotkey room, at its field's height
- **Theme:** Draw arrows and clear buttons that fit the overlay
- **Theme:** Draw lines between list items in the accent
- **Theme:** Show the headers of grouped lists in the accent

### Refactoring

- **Menus:** Share the fields that set what an item does

<details>
<summary>Maintenance (1)</summary>

- **Economy:** Stop the test server without a delay

</details>

## 0.13.1 (2026-12-21)

### Fixes

- **Economy:** Show the panel behind the column titles
- **Theme:** Stop controls from following windows' colors

## 0.13.0 (2026-12-21)

### Features

- **App:** Replace the logo with a life and mana gem
- **App:** Use Inter as poetk's font everywhere
- **App:** Add an option to start poetk with Windows
- **App:** Log when the game gets and loses focus
- **Clipboard:** Put hotkeys of other tools in the radial menu
- **Craft Assist:** Copy the item under the mouse into the log
- **Craft Assist:** Show the item and what can be used on it
- **Craft Assist:** Show what the basic currency can do to the item
- **Craft Assist:** Show what essences and alloys do
- **Craft Assist:** Show how omens change the outcomes
- **Craft Assist:** Say how many more mods fit on the item
- **Craft Assist:** Show what an Orb of Alchemy adds
- **Craft Assist:** Show which of the item's mods a craft changes
- **Craft Assist:** Show what liquid emotions and fluxes do
- **Craft Assist:** Show which mods abyssal bones can offer
- **Craft Assist:** Show what the marks of reforging do
- **Craft Assist:** List everything that can still roll
- **Craft Assist:** Read items in the game's other languages
- **Craft Assist:** Say when an item may be too new for the data
- **Craft Assist:** Leave out omens the league doesn't have
- **Craft Assist:** Pick currency and omens above the outcomes
- **Craft Assist:** Move the note on the chances to a tooltip
- **Craft Assist:** Sort the currency into tabs
- **Craft Assist:** Pick omens like the currency
- **Craft Assist:** Describe the currency only in its tooltip
- **Craft Assist:** Group the mods of the item
- **Craft Assist:** Show lost mods only in the item's list
- **Craft Assist:** Show the item on a temporary panel
- **Craft Assist:** Show the game's text when outcomes aren't known
- **Craft Assist:** List outcomes like the item's mods
- **Craft Assist:** Rename the read item hotkey to open craft assist
- **Economy:** Show the prices of the league the user plays in
- **Economy:** Sort the list by clicking a column's header
- **Economy:** Search with regular expressions as in the game
- **Game Data:** Ship the game's data for tools
- **Game Data:** Tell which items are only in Standard
- **Options:** Name the current league
- **Options:** Show each tool's icon before its name
- **Options:** Set the overlay opacity per mode with sliders
- **Options:** Choose the theme from tiles with a preview
- **Options:** Show icons before general and about
- **Options:** Reset hotkeys to their default
- **Options:** Rename the mode toggle to toggle interactive mode
- **Overlay:** Show a notice over the game when poetk is ready
- **Overlay:** Show the shortcut as keys and mark problems in the startup banner
- **Overlay:** Move the mouse back after a choice in a radial menu
- **Overlay:** Add temporary panels
- **Overlay:** Set the opacity of the panels' backgrounds
- **poetk:** Let tools use each other's hotkeys without a key
- **poetk:** Let tools press keys for the player
- **poetk:** Let the user choose the league they play in

### Fixes

- **App:** Don't lose the game's focus to a late notification
- **Craft Assist:** Don't leave the item details open after reading
- **Craft Assist:** Keep the labels together on a resized panel
- **Craft Assist:** Stop outcome rows from opening windows
- **Game Data:** Let liquid emotions only replace mods of their kind
- **Game Data:** Count the affixes that a base allows
- **Overlay:** Give every line of the startup banner room to show
- **Overlay:** Keep panels and their titles on the screen
- **Theme:** Draw sliders and checkboxes in the theme's accent
- **Theme:** Give sliders the accent of the theme just chosen

### Refactoring

- **Craft Assist:** Separate results from the crafts

### Documentation

- **Craft Assist:** Describe how crafting works
- **Craft Assist:** Base the data on poe-automine
- **Craft Assist:** Say where the rules come from

<details>
<summary>Maintenance (4)</summary>

- **Game Data:** Cover the limit of a base on magic items
- **Leagues:** Give poe.ninja the same contact as Economy
- **poetk:** Move the release steps into a skill
- **poetk:** Check for league and poe.ninja updates before releasing

</details>

## 0.12.0 (2026-12-14)

### Features

- **Economy:** Show prices in the currencies the user chooses
- **Options:** Show a set of an enum as a checkbox per member

### Fixes

- **Panel:** Show a minimized panel again when its tool opens it

## 0.11.0 (2026-12-13)

### Features

- **Economy:** Search the prices of poe.ninja's currency exchange
- **Economy:** Show the search results in a list
- **Economy:** Log each load from poe.ninja
- **Economy:** Name the league in the panel's title
- **Economy:** Choose the league from a drop-down
- **Economy:** Show a graph of the last 7 days
- **Economy:** Keep favorite prices on the panel
- **Economy:** Make showing favorites while playing optional
- **Leagues:** Ship the leagues and a picker for league options
- **Panel:** Let tools show a panel only in interactive mode

### Fixes

- **Economy:** Use poe.ninja's public API as its docs ask
- **Overlay:** Keep a resized panel's widgets together at the top

### Documentation

- **Economy:** Describe the search results as a list
- **poetk:** Show tools how to log

<details>
<summary>Maintenance (1)</summary>

- **poetk:** Add a skill to check poe.ninja's API for changes

</details>

## 0.10.0 (2026-12-11)

### Features

- **Campaign Guide:** Mark towns among the next steps with a house
- **Zones:** Export TOWN_ICON, the house that marks towns
- **Zones:** Update the zones for Path of Exile 2 1.0

### Fixes

- **Campaign Guide:** Don't flash level notes as a window of their own
- **Options:** Don't flash the hotkey warning as a window of its own

## 0.9.0 (2026-12-06)

> [!WARNING]
> This release has 1 breaking change. Read what to do about it before you update.

### Breaking changes

- **Campaign Guide: Rename Campaign Buddy to Campaign Guide**\
The tool id changed from campaign-buddy to campaign-guide, so the Campaign Guide starts without the old options, progress and panel position. Choose the route file again on the Campaign Guide page of the options. Routes and progress saved before stay in the old tools/campaign-buddy folder of poetk's data folder.

### Features

- **Campaign Buddy:** Start over, level note list, hotkeys, XP warning
- **Options:** Group options under a heading with Group
- **Options:** Switch tools on and off behind their names
- **Updates:** Gray out update checks when poetk can't update itself
- **Zones:** Look up a zone by id with ZoneList.zone

### Fixes

- **Options:** Line up option labels with the page heading
- **Overlay:** Return to passive mode on the release of a background click

### Refactoring

- **Campaign Guide:** Rename Campaign Buddy to Campaign Guide *(breaking)*

<details>
<summary>Maintenance (1)</summary>

- **Campaign Buddy:** Show start over as an arrow to the first step

</details>

## 0.8.0 (2026-12-05)

> [!WARNING]
> This release has 5 breaking changes. Read what to do about them before you update.

### Breaking changes

- **poetk: Keep option editors to poetk's own option types**\
poetk no longer exports OptionEditor, Editor and EditorContext. Options use the types poetk offers, like Hotkey, ZoneId and Placeholder.

- **poetk: Make ToolContext.name and StateFile's file read-only**\
ToolContext.name, StateFile.path and StateFile.model can only be read. Change a panel's title with Panel.title, and make another StateFile for another file.

- **Testing: Let tool tests act like the user, not reach the overlay**\
ToolTester no longer has overlay, client_log, log_path, tool_class and tool_id, and poetk.testing no longer exports ConfigSection, Overlay, OverlayPanel and StateFile. Set options with tester.config = MyConfig(...) instead of tester.config.update(...). Use tester.panels, tester.frame, tester.resize, tester.show and tester.game_focused instead of the overlay, and import StateFile from poetk.

- **Theme: Keep tools from switching the user's theme**\
theme.set_current is gone from the public API. Tools follow the theme the user chose with theme.current, theme.follow and theme.style.

- **Tool: Keep ToolContext's cleanup to poetk**\
ToolContext.close and ToolContext.owns are gone from the public API. poetk cleans up when the tool stops; a tool removes single things with the functions that add_hotkey, subscribe and the like return, or with remove_panel and remove_radial_menu.

### Features

- **Overlay:** Put the icon bar's grip next to the options icon
- **Overlay:** Cover the monitor the game is on
- **poetk:** Add save_text, and let the tools save their files with it
- **Testing:** Let tool tests act like the user, not reach the overlay *(breaking)*

### Fixes

- **App:** Stop the tools before the installer starts
- **poetk:** Keep calling handlers after one of them fails

### Refactoring

- **Overlay:** Stop exporting the private panel menu
- **poetk:** Keep the handlers of each event in one helper
- **poetk:** Keep option editors to poetk's own option types *(breaking)*
- **poetk:** Make ToolContext.name and StateFile's file read-only *(breaking)*
- **Theme:** Keep tools from switching the user's theme *(breaking)*
- **Tool:** Keep ToolContext's cleanup to poetk *(breaking)*

### Documentation

- **Reference:** Show only what poetk exports

## 0.7.0 (2026-12-04)

### Features

- **App:** Install updates without showing the installer
- **Overlay:** Let the user move and turn the icon bar

<details>
<summary>Maintenance (1)</summary>

- **Docs:** Deploy to pages in a job of its own

</details>

## 0.6.0 (2026-12-04)

> [!WARNING]
> This release has 2 breaking changes. Read what to do about them before you update.

### Breaking changes

- **Overlay: Set the overlay's state through properties**\
Tests that drive the overlay set its state by assignment. Write `overlay.mode = mode` instead of `overlay.set_mode(mode)`, and likewise `overlay.game_focused`, `overlay.opacity`, `overlay.cover` and `overlay.panel_options`.

- **poetk: Follow python's conventions in the tool api**\
Tools set state by assignment rather than with set_ methods. Write `panel.title = title` instead of `panel.set_title(title)`, and likewise `panel.icon`, `panel.close_handler`, `menu.items`, `view.max_height` and `tester.mode`. `ZonePicker.zone` is a property that replaces `zone()` and `set_zone()`. Open a radial menu at a point with `menu.open((x, y))` instead of a `QPoint`, and remove it with `context.remove_radial_menu(menu)` instead of `menu.delete()`.

### Features

- **App:** Check for updates at a set interval, or right away
- **Tool:** Add timers and file watchers to the tool context

### Refactoring

- **Overlay:** Set the overlay's state through properties *(breaking)*
- **poetk:** Follow python's conventions in the tool api *(breaking)*
- **poetk:** Use properties for readable state inside poetk and its tools
- **Radial Menu:** Give an item's center as an (x, y) tuple
- **Tools:** Use the context's timers and file watchers

### Documentation

- **Agents:** Follow python's conventions rather than qt's in the api

<details>
<summary>Maintenance (1)</summary>

- **Docs:** Name the release in the documentation's header

</details>

## 0.5.1 (2026-12-04)

### Fixes

- **App:** Don't crash on clicks left of the general and about pages
- **App:** Run only one poetk at a time

## 0.5.0 (2026-12-04)

### Features

- **App:** Offer new releases over the whole overlay
- **Overlay:** Let a widget cover the whole overlay in interactive mode

## 0.4.0 (2026-12-04)

> [!WARNING]
> This release has 1 breaking change. Read what to do about it before you update.

### Breaking changes

- **Theme: Let the user choose the overlay's theme**\
poetk.theme no longer has GOLD, TEXT, DIM, HEADING_STYLE and DIM_STYLE, as fixed colors can't follow the theme. Replace label.setStyleSheet(theme.HEADING_STYLE) with theme.style_heading(label), DIM_STYLE likewise with theme.style_dim, and colors in your own style sheets with theme.style(widget, lambda colors: f"color: {colors.accent};"), using colors.accent, colors.text and colors.dim for GOLD, TEXT and DIM. Where you painted with them, read theme.current() while painting. Load SVG icons with theme.icon(path) rather than QIcon.

### Features

- **Theme:** Let the user choose the overlay's theme *(breaking)*

<details>
<summary>Maintenance (1)</summary>

- **Changelog:** Keep migration notes as their author wrote them

</details>

## 0.3.0 (2026-12-04)

### Features

- **App:** Update poetk from its github releases with velopack
- **Session Stats:** Bundle session stats with the windows build

### Documentation

- **poetk:** Set the site url to the github pages address
- **Readme:** Link the documentation on github pages

## 0.2.0 (2026-12-04)

> [!WARNING]
> This release has 1 breaking change. Read what to do about it before you update.

### Breaking changes

- **Heatmap: Remove the heatmap tool**\
The Heatmap tool is gone. Its recording stays in %APPDATA%\poetk\tools\heatmap and can be deleted.

### Features

- **Example:** Turn the example into a session stats tool
- **Example:** Count session time only while the game has focus
- **Heatmap:** Remove the heatmap tool *(breaking)*

### Fixes

- **Release:** Raise the minor version for breaking changes before 1.0.0

### Refactoring

- **Session Stats:** Rename the example tool to session stats

<details>
<summary>Maintenance (1)</summary>

- **poetk:** Put breaking changes first in the changelog

</details>

## 0.1.0 (2026-12-03)

> [!WARNING]
> This release has 13 breaking changes. Read what to do about them before you update.

### Breaking changes

- **Campaign Buddy: Open the route editor from the campaign buddy**\
the Campaign Buddy Editor tool is gone. Open the editor with "Edit route" on the Campaign Buddy's panel instead.

- **Campaign Buddy: Write notes in Markdown**\
notes in route files are a Markdown string. Routes with a list of notes still load, with each note as a bullet, and are saved in the new form.

- **Client Log: Create log events with keyword arguments**\
create events with keywords, e.g. AreaGenerated(timestamp=now, area_id="G1_1", level=1, seed=0).

- **Config: Store options and the panel layout as json**\
config.toml and layout.toml are no longer read. Options and panel positions start from their defaults, or can be copied to config.json and layout.json by hand.

- **Hotkeys: Keep the hotkey rules in one framework module**\
import Hotkey and HotkeyError from poetk (or poetk.hotkeys) instead of poetk.config and poetk.tool. Global hotkeys reject letters, digits and Space without a modifier.

- **Notes: Fill resized panels**\
the Notes option Max height is gone. Resize the panel instead; until then, notes grow up to 400 pixels as before.

- **Notes: Split notes into an editor and note panels**\
the Next note and Previous note hotkeys are gone; choose the note on each note panel instead. Show/hide now hides or shows all note panels. Note panels start at the default place once, as the old panel's saved position and size don't carry over.

- **poetk: Make poetk the only import for tools**\
import tool API names from poetk, not from its modules. MIN_TEXT_WIDTH and MIN_TEXT_HEIGHT moved to poetk.theme.

- **Speedrun Timer: Remove the comparison with a saved run**\
the Compare with option is gone. poetk keeps the saved value in the configuration file until the tool's options are saved again.

- **Tool: Give each tool a data folder**\
ToolContext takes a required keyword argument data_dir. Tests that create a context must pass a folder, e.g. a temporary one.

- **Tool: Give tools a panel handle**\
ToolContext.open_panel(panel), close_panel(panel), is_hidden_when_passive(panel) and set_hidden_when_passive(panel, hidden) are now panel.open(), panel.close() and panel.hidden_when_passive. OverlayPanel is no longer exported; use Panel.

- **Tool: Tidy the tool context's API**\
ToolContext takes tool_id instead of panel_id, and GlobalConfig moves from poetk.config to poetk.app.global_config.

- **Zones: Update the zone list and remove its generator**\
`python -m poetk.update_zones` is gone.

### Features

- **App:** Add overlay application with options dialog and tray icon
- **App:** Give the tray icon a poetk icon
- **App:** Show the options inside the overlay
- **App:** Hide the overlay while the game is not focused
- **App:** Add a button to reset panel positions
- **App:** Show the options on pages and resolve invalid options there
- **App:** Set the tool pages apart in the options' page list
- **App:** Log to a file next to the options
- **App:** Log each tool that starts
- **App:** Show the license and ggg's notice on the about page
- **Campaign Buddy:** Add the route model and zone list
- **Campaign Buddy:** Follow the route and show its notes
- **Campaign Buddy:** Edit routes on the overlay
- **Campaign Buddy:** Open the route editor from the campaign buddy *(breaking)*
- **Campaign Buddy:** Show where you are on the route as breadcrumbs
- **Campaign Buddy:** Use icon buttons around the step list
- **Campaign Buddy:** Only mark the route as changed when it differs from its file
- **Campaign Buddy:** Name the route in the panel title
- **Campaign Buddy:** Write notes in Markdown *(breaking)*
- **Clipboard:** Write saved texts into the game from a radial menu
- **Clipboard:** Mark texts that send themselves in the list
- **Clipboard:** Put the label before the text
- **Config:** Store options and the panel layout as json *(breaking)*
- **Config:** Let options choose zones by name
- **Config:** Record hotkeys in the options
- **Config:** Pause hotkeys while recording one
- **Example:** Greet the player by configured name
- **Example:** Show the current area from the client log
- **Example:** Add a target level option
- **Heatmap:** Add a heatmap of the mouse while you play
- **Hotkeys:** Allow plain keys as hotkeys, with a warning
- **Notes:** Show and edit markdown notes
- **Notes:** Order notes by drag and drop
- **Notes:** Tick checklists on the overlay
- **Notes:** Search notes
- **Notes:** Follow changes made outside poetk
- **Notes:** Switch and show notes with hotkeys
- **Notes:** List notes left of the note
- **Notes:** Fill resized panels *(breaking)*
- **Notes:** Keep a resized panel as wide as the note in passive mode
- **Notes:** Split notes into an editor and note panels *(breaking)*
- **Notes:** Let the last note panel be closed too
- **Options:** Enable tools from the page list
- **Options:** Let option types bring their own editor
- **Options:** Show what empty text and path fields stand for
- **Options:** Show the detected client log in its empty field
- **Overlay:** Move panels by dragging their title
- **Overlay:** Leave interactive mode by clicking outside the panels
- **Overlay:** Darken the game while in interactive mode
- **Overlay:** Remember where panels were moved to
- **Overlay:** Add a hover menu to reset or hide single panels
- **Overlay:** Style multi-line text fields on panels
- **Overlay:** Show open panels again when returning to interactive mode
- **Overlay:** Open a tool's options from its panel menu
- **Overlay:** Draw the panel menu and options buttons as icons
- **Overlay:** Let tools change their panel's title
- **Overlay:** Resize panels by dragging
- **Overlay:** Minimize and close panels from their title bar
- **Overlay:** Let tools draw over the whole screen with layers
- **Panel:** Show widgets only in interactive mode
- **poetk:** Add framework API stubs with usage tests
- **poetk:** Implement framework
- **Radial Menu:** Let tools offer a radial menu
- **Speedrun Timer:** Time runs and list their events
- **Speedrun Timer:** Choose start and finish zones by name
- **Speedrun Timer:** Save runs
- **Speedrun Timer:** Compare with a saved run
- **Speedrun Timer:** Control the timer with hotkeys
- **Speedrun Timer:** Remove the comparison with a saved run *(breaking)*
- **Testing:** Run tools in tests like poetk does
- **Tool:** Give each tool a data folder *(breaking)*
- **Tool:** Let tools read the overlay's current mode
- **Tool:** Let tools add more panels, also ones opened on demand
- **Tool:** Let tools register global hotkeys
- **Tool:** Let tools hide their panels in passive mode
- **Tool:** Keep tool state in typed state files
- **Tool:** Let tools remove panels they added
- **Tool:** Let tools follow the game's focus right away
- **Tools:** Let users press the hotkeys of the built-in tools
- **Tools:** Let the timer and campaign buddy fill resized panels
- **Tools:** Show what empty folder and character options mean
- **Tools:** Close note panels and the route editor from their title
- **Tools:** Give every panel an icon for its minimized button
- **Widgets:** Share the overlay's theme and icon buttons
- **Zones:** Update the zone list and remove its generator *(breaking)*
- **Zones:** Add each zone's area level
- **Zones:** Add towns, waypoints, bosses, connections and stages
- **Zones:** Show area levels and mark towns in the zone picker
- **Zones:** List each act's zones in campaign order

### Fixes

- **App:** Quit cleanly on ctrl+c
- **App:** Keep the overlay hidden when opening the tray menu
- **App:** Give the game the focus back when the overlay turns passive
- **Campaign Buddy:** Show steps without their zone to keep the panel small
- **Campaign Buddy:** Keep the panel narrow in interactive mode
- **Campaign Buddy:** Keep sections in the step list from being chosen
- **Clipboard:** Set the tab order without a qt warning
- **Notes:** Keep the panel's size when toggling edit
- **Notes:** Order notes on systems without creation times
- **Overlay:** Stop flickering when switching modes
- **Overlay:** Keep panels in place when switching modes
- **Overlay:** Show the panel menu again after dropping a panel
- **Overlay:** Keep on-demand panels as wide as their content
- **Overlay:** Grey out disabled buttons on panels
- **Overlay:** Open the options from the options icon again
- **Overlay:** Draw the reset icon as an undo arrow
- **Overlay:** Keep resized panels large enough for their content
- **poetk:** Make type check and tests pass on windows
- **Speedrun Timer:** Show even splits in a neutral colour
- **State:** Replace state and option files only once fully written
- **Tool:** Make tool options optional
- **Zones:** Keep act headers in the zone picker from being chosen

### Performance

- **Clipboard:** Write texts right away
- **Heatmap:** Keep the recording in a compact binary file

### Refactoring

- **Client Log:** Create log events with keyword arguments *(breaking)*
- **Hotkeys:** Keep the hotkey rules in one framework module *(breaking)*
- **Overlay:** Size panels the same in and out of the layout
- **Overlay:** Split the overlay into a package
- **poetk:** Make poetk the only import for tools *(breaking)*
- **Tool:** Give tools a panel handle *(breaking)*
- **Tool:** Tidy the tool context's API *(breaking)*
- **Widgets:** Share the zone picker's group headers
- **Widgets:** Share the markdown view
- **Zones:** Move the zone list into the framework

### Documentation

- **Agents:** State target python version and platform
- **Agents:** Describe workspace layout
- **Campaign Buddy:** Confirm the interlude zones against poe2db
- **Campaign Buddy:** Document the campaign buddy and its editor
- **poetk:** Add AGENTS.md with agent guidelines
- **poetk:** Add TASK.md with MVP scope and requirements
- **poetk:** Describe poetk in README
- **poetk:** Set up user documentation with zensical
- **poetk:** Remove TASK.md now that the MVP is complete
- **poetk:** Group the built-in tools under their own section
- **poetk:** List the built-in tools after writing tools
- **poetk:** Describe how agents release poetk

### Reverted

- **poetk:** Remove the wealth tracker skeleton for now

<details>
<summary>Maintenance (23)</summary>

- **Campaign Buddy:** Add the package skeleton and task description
- **Campaign Buddy:** Remove the finished task description
- **Notes:** Add the package skeleton and task description
- **Notes:** Remove the finished task description
- **Notes:** Click checklist lines on their text, whatever the font
- **poetk:** Initialize uv workspace with example tool
- **poetk:** Add pydantic, pyside6-essentials and pytest-qt
- **poetk:** Add forgejo workflow for checks and docs deployment (#1)
- **poetk:** Publish docs under the user and repository path on pages (#2)
- **poetk:** Remove the docs deployment (#3)
- **poetk:** Ignore personal campaign buddy routes
- **poetk:** Upgrade locked dependencies
- **poetk:** Run the checks on GitHub too
- **poetk:** Build poetk.exe for Windows, on GitHub's Windows runner
- **poetk:** License poetk under the MIT license
- **poetk:** Bundle the third-party licenses with the windows build
- **poetk:** Keep github's build artifacts for 7 days
- **poetk:** Publish each release's documentation on github pages
- **poetk:** Generate the changelog with git-cliff
- **poetk:** Release poetk and its tools under one version
- **Speedrun Timer:** Add the package skeleton and task description
- **Speedrun Timer:** Remove the finished task description
- **Wealth Tracker:** Add the package skeleton and task description

</details>

