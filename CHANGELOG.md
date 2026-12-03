# Changelog

All notable changes to poetk and its built-in tools. Versions follow
[Semantic Versioning](https://semver.org/): until 1.0.0, a breaking change
raises the minor version, e.g. from 0.1.x to 0.2.0.

## 0.1.0 (2026-12-03)

### Features

- Add framework API stubs with usage tests
- **example:** Greet the player by configured name
- **example:** Show the current area from the client log
- Implement framework
- **app:** Add overlay application with options dialog and tray icon
- **app:** Give the tray icon a poetk icon
- **app:** Show the options inside the overlay
- **overlay:** Move panels by dragging their title
- **overlay:** Leave interactive mode by clicking outside the panels
- **app:** Hide the overlay while the game is not focused
- **overlay:** Darken the game while in interactive mode
- **overlay:** Remember where panels were moved to
- **app:** Add a button to reset panel positions
- **overlay:** Add a hover menu to reset or hide single panels
- **example:** Add a target level option
- **app:** Show the options on pages and resolve invalid options there
- **app:** Set the tool pages apart in the options' page list
- **Breaking:** **config:** Store options and the panel layout as json
- **Breaking:** **tool:** Give each tool a data folder
- **campaign-buddy:** Add the route model and zone list
- **tool:** Let tools read the overlay's current mode
- **campaign-buddy:** Follow the route and show its notes
- **overlay:** Style multi-line text fields on panels
- **campaign-buddy:** Edit routes on the overlay
- **tool:** Let tools add more panels, also ones opened on demand
- **Breaking:** **campaign-buddy:** Open the route editor from the campaign buddy
- **campaign-buddy:** Show where you are on the route as breadcrumbs
- **campaign-buddy:** Use icon buttons around the step list
- **overlay:** Show open panels again when returning to interactive mode
- **overlay:** Open a tool's options from its panel menu
- **campaign-buddy:** Only mark the route as changed when it differs from its file
- **overlay:** Draw the panel menu and options buttons as icons
- **overlay:** Let tools change their panel's title
- **campaign-buddy:** Name the route in the panel title
- **Breaking:** **campaign-buddy:** Write notes in Markdown
- **tool:** Let tools register global hotkeys
- **speedrun-timer:** Time runs and list their events
- **config:** Let options choose zones by name
- **speedrun-timer:** Choose start and finish zones by name
- **speedrun-timer:** Save runs
- **speedrun-timer:** Compare with a saved run
- **speedrun-timer:** Control the timer with hotkeys
- **Breaking:** **speedrun-timer:** Remove the comparison with a saved run
- **tool:** Let tools hide their panels in passive mode
- **notes:** Show and edit markdown notes
- **notes:** Order notes by drag and drop
- **notes:** Tick checklists on the overlay
- **notes:** Search notes
- **notes:** Follow changes made outside poetk
- **notes:** Switch and show notes with hotkeys
- **config:** Record hotkeys in the options
- **tools:** Let users press the hotkeys of the built-in tools
- **config:** Pause hotkeys while recording one
- **options:** Enable tools from the page list
- **notes:** List notes left of the note
- **overlay:** Resize panels by dragging
- **Breaking:** **notes:** Fill resized panels
- **tools:** Let the timer and campaign buddy fill resized panels
- **testing:** Run tools in tests like poetk does
- **options:** Let option types bring their own editor
- **widgets:** Share the overlay's theme and icon buttons
- **tool:** Keep tool state in typed state files
- **radial-menu:** Let tools offer a radial menu
- **hotkeys:** Allow plain keys as hotkeys, with a warning
- **clipboard:** Write saved texts into the game from a radial menu
- **clipboard:** Mark texts that send themselves in the list
- **clipboard:** Put the label before the text
- **panel:** Show widgets only in interactive mode
- **notes:** Keep a resized panel as wide as the note in passive mode
- **tool:** Let tools remove panels they added
- **Breaking:** **notes:** Split notes into an editor and note panels
- **options:** Show what empty text and path fields stand for
- **tools:** Show what empty folder and character options mean
- **options:** Show the detected client log in its empty field
- **notes:** Let the last note panel be closed too
- **overlay:** Minimize and close panels from their title bar
- **tools:** Close note panels and the route editor from their title
- **tools:** Give every panel an icon for its minimized button
- **tool:** Let tools follow the game's focus right away
- **overlay:** Let tools draw over the whole screen with layers
- **heatmap:** Add a heatmap of the mouse while you play
- **Breaking:** **zones:** Update the zone list and remove its generator
- **zones:** Add each zone's area level
- **zones:** Add towns, waypoints, bosses, connections and stages
- **zones:** Show area levels and mark towns in the zone picker
- **zones:** List each act's zones in campaign order
- **app:** Log to a file next to the options
- **app:** Log each tool that starts
- **app:** Show the license and ggg's notice on the about page

### Fixes

- Make type check and tests pass on windows
- **app:** Quit cleanly on ctrl+c
- **overlay:** Stop flickering when switching modes
- **overlay:** Keep panels in place when switching modes
- **tool:** Make tool options optional
- **overlay:** Show the panel menu again after dropping a panel
- **app:** Keep the overlay hidden when opening the tray menu
- **campaign-buddy:** Show steps without their zone to keep the panel small
- **campaign-buddy:** Keep the panel narrow in interactive mode
- **overlay:** Keep on-demand panels as wide as their content
- **app:** Give the game the focus back when the overlay turns passive
- **overlay:** Grey out disabled buttons on panels
- **overlay:** Open the options from the options icon again
- **overlay:** Draw the reset icon as an undo arrow
- **zones:** Keep act headers in the zone picker from being chosen
- **campaign-buddy:** Keep sections in the step list from being chosen
- **speedrun-timer:** Show even splits in a neutral colour
- **notes:** Keep the panel's size when toggling edit
- **overlay:** Keep resized panels large enough for their content
- **notes:** Order notes on systems without creation times
- **clipboard:** Set the tab order without a qt warning
- **state:** Replace state and option files only once fully written

### Performance

- **clipboard:** Write texts right away
- **heatmap:** Keep the recording in a compact binary file

### Refactoring

- **zones:** Move the zone list into the framework
- **widgets:** Share the zone picker's group headers
- **widgets:** Share the markdown view
- **overlay:** Size panels the same in and out of the layout
- **Breaking:** **client_log:** Create log events with keyword arguments
- **Breaking:** **tool:** Give tools a panel handle
- **Breaking:** **hotkeys:** Keep the hotkey rules in one framework module
- **Breaking:** **tool:** Tidy the tool context's API
- **overlay:** Split the overlay into a package
- **Breaking:** Make poetk the only import for tools

### Documentation

- Add AGENTS.md with agent guidelines
- Add TASK.md with MVP scope and requirements
- **agents:** State target python version and platform
- **agents:** Describe workspace layout
- Describe poetk in README
- Set up user documentation with zensical
- Remove TASK.md now that the MVP is complete
- **campaign-buddy:** Confirm the interlude zones against poe2db
- **campaign-buddy:** Document the campaign buddy and its editor
- Group the built-in tools under their own section
- List the built-in tools after writing tools
- Describe how agents release poetk

### Reverted

- Remove the wealth tracker skeleton for now

### Maintenance

- Initialize uv workspace with example tool
- Add pydantic, pyside6-essentials and pytest-qt
- Add forgejo workflow for checks and docs deployment (#1)
- Publish docs under the user and repository path on pages (#2)
- Remove the docs deployment (#3)
- **campaign-buddy:** Add the package skeleton and task description
- Ignore personal campaign buddy routes
- **campaign-buddy:** Remove the finished task description
- **speedrun-timer:** Add the package skeleton and task description
- **speedrun-timer:** Remove the finished task description
- **notes:** Add the package skeleton and task description
- **notes:** Remove the finished task description
- **notes:** Click checklist lines on their text, whatever the font
- Upgrade locked dependencies
- **wealth-tracker:** Add the package skeleton and task description
- Run the checks on GitHub too
- Build poetk.exe for Windows, on GitHub's Windows runner
- License poetk under the MIT license
- Bundle the third-party licenses with the windows build
- Keep github's build artifacts for 7 days
- Publish each release's documentation on github pages
- Generate the changelog with git-cliff
- Release poetk and its tools under one version
