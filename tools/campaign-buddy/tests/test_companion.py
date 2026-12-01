from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from poetk_campaign_buddy.companion import (
    NO_ROUTE_MESSAGE,
    PROGRESS_FILE_NAME,
    CampaignBuddy,
    CampaignBuddyConfig,
)
from poetk_campaign_buddy.panel import PANEL_WIDTH
from poetk_campaign_buddy.progress import load_progress
from poetk_campaign_buddy.route import LevelNote, Route, Section, Step, save_route
from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot

from poetk.client_log import ClientLog
from poetk.config import ConfigSection, ConfigStore
from poetk.overlay import Overlay, OverlayPanel
from poetk.tool import ToolContext

ROUTE = Route(
    name="League start",
    sections=[
        Section(
            name="Act 1",
            steps=[
                Step(zone="G1_2", notes="Find the Mud Burrow entrance"),
                Step(zone="G1_3", notes="Kill the Devourer"),
            ],
        ),
        Section(
            name="Act 2",
            steps=[Step(zone="G2_1", notes="Find the caravan")],
        ),
    ],
    levels=[
        LevelNote(level=5, notes="Get a second skill"),
        LevelNote(level=12, notes="Swap to Lightning Arrow"),
    ],
)

type StartTool = Callable[[], CampaignBuddy]


@pytest.fixture
def route_file(tmp_path: Path) -> Path:
    path = tmp_path / "route.json"
    save_route(ROUTE, path)
    return path


@pytest.fixture
def data_dir(tool_data_root: Path) -> Path:
    return tool_data_root / "campaign-buddy"


@pytest.fixture
def config(
    config_store: ConfigStore, route_file: Path
) -> ConfigSection[CampaignBuddyConfig]:
    section = config_store.register("tools.campaign-buddy", CampaignBuddyConfig)
    config_store.load()
    section.update(CampaignBuddyConfig(route_file=route_file))
    return section


@pytest.fixture
def start_tool(
    config: ConfigSection[CampaignBuddyConfig],
    client_log: ClientLog,
    overlay: Overlay,
    data_dir: Path,
) -> Iterator[StartTool]:
    """Start the companion, as poetk does. Can start it again, like a restart."""
    started: list[tuple[CampaignBuddy, ToolContext[CampaignBuddyConfig]]] = []

    def start() -> CampaignBuddy:
        for tool, context in started:
            tool.stop()
            context.close()
        started.clear()
        context = ToolContext(
            CampaignBuddy.name, config, client_log, overlay, data_dir=data_dir
        )
        tool = CampaignBuddy(context)
        tool.start()
        started.append((tool, context))
        return tool

    yield start
    for tool, context in started:
        tool.stop()
        context.close()


@pytest.fixture
def tool(start_tool: StartTool) -> CampaignBuddy:
    return start_tool()


@pytest.fixture
def enter(
    client_log: ClientLog, write_log: Callable[[str], None]
) -> Callable[[str], None]:
    """Let the player enter the area with the given id."""

    def enter_area(area_id: str) -> None:
        write_log(f'Generating level 2 area "{area_id}" with seed 1')
        client_log.poll()

    return enter_area


@pytest.fixture
def level_up(
    client_log: ClientLog, write_log: Callable[[str], None]
) -> Callable[[str, int], None]:
    """Let the named character reach the given level."""

    def reach(character: str, level: int) -> None:
        write_log(f": {character} (Ranger) is now level {level}")
        client_log.poll()

    return reach


def change_options(
    config: ConfigSection[CampaignBuddyConfig], **changes: object
) -> None:
    config.update(config.value.model_copy(update=changes))


class TestRoute:
    def test_shows_the_first_step(self, tool: CampaignBuddy) -> None:
        assert tool.step_view.breadcrumbs.text() == "Act 1 / Clearfell"
        assert tool.step_view.notes.text() == "Find the Mud Burrow entrance"
        assert (
            tool.step_view.upcoming.text()
            == "Then: Mud Burrow\nThen: Vastiri Outskirts"
        )

    def test_title_names_the_route(self, tool: CampaignBuddy, overlay: Overlay) -> None:
        assert overlay.panels[0].title == "Campaign Buddy (League start)"

    def test_asks_for_a_route_without_one(
        self,
        start_tool: StartTool,
        config: ConfigSection[CampaignBuddyConfig],
        overlay: Overlay,
    ) -> None:
        change_options(config, route_file=None)

        tool = start_tool()

        assert tool.step_view.notes.text() == NO_ROUTE_MESSAGE
        assert overlay.panels[0].title == "Campaign Buddy"
        assert not tool.controls.previous.isEnabled()
        assert not tool.controls.next.isEnabled()
        assert not tool.controls.steps.isEnabled()
        assert tool.controls.edit.isEnabled()

    def test_tells_if_the_route_file_is_missing(
        self, start_tool: StartTool, route_file: Path
    ) -> None:
        route_file.unlink()

        tool = start_tool()

        assert tool.step_view.notes.text().startswith("Can't read route.json: ")

    def test_tells_if_the_route_files_folder_is_missing(
        self,
        start_tool: StartTool,
        config: ConfigSection[CampaignBuddyConfig],
        tmp_path: Path,
    ) -> None:
        change_options(config, route_file=tmp_path / "gone" / "route.json")

        tool = start_tool()

        assert tool.step_view.notes.text().startswith("Can't read route.json: ")

    def test_tells_where_the_route_file_is_invalid(
        self, start_tool: StartTool, route_file: Path
    ) -> None:
        route_file.write_text(
            '{"name": "Broken", "sections": [{"name": "Act 1", "steps": [{}]}]}',
            encoding="utf-8",
        )

        tool = start_tool()

        assert tool.step_view.notes.text() == (
            "route.json isn't a valid route: sections.0.steps.0.zone: Field required"
        )

    def test_tells_if_the_route_file_isnt_json(
        self, start_tool: StartTool, route_file: Path
    ) -> None:
        route_file.write_text("not json", encoding="utf-8")

        tool = start_tool()

        assert tool.step_view.notes.text().startswith(
            "route.json isn't a valid route: "
        )

    def test_tells_if_the_route_has_no_steps(
        self, start_tool: StartTool, route_file: Path
    ) -> None:
        save_route(Route(name="Empty"), route_file)

        tool = start_tool()

        assert tool.step_view.notes.text() == "Empty has no steps yet."

    def test_lists_as_many_upcoming_steps_as_configured(
        self, tool: CampaignBuddy, config: ConfigSection[CampaignBuddyConfig]
    ) -> None:
        change_options(config, upcoming_steps=1)

        assert tool.step_view.upcoming.text() == "Then: Mud Burrow"

    def test_reloads_the_route_when_its_file_changes(
        self, tool: CampaignBuddy, route_file: Path, qtbot: QtBot
    ) -> None:
        changed = ROUTE.model_copy(deep=True)
        changed.sections[0].steps[0].notes = "**Rewritten**"

        save_route(changed, route_file)

        qtbot.waitUntil(lambda: tool.step_view.notes.text() == "Rewritten")

    def test_reloads_the_route_when_its_file_appears(
        self, start_tool: StartTool, route_file: Path, qtbot: QtBot
    ) -> None:
        route_file.unlink()
        tool = start_tool()

        save_route(ROUTE, route_file)

        qtbot.waitUntil(
            lambda: tool.step_view.breadcrumbs.text() == "Act 1 / Clearfell"
        )


class TestProgress:
    def test_entering_the_next_zone_moves_on(
        self, tool: CampaignBuddy, enter: Callable[[str], None]
    ) -> None:
        enter("G1_3")

        assert tool.step_view.breadcrumbs.text() == "Act 1 / Mud Burrow"

    def test_other_zones_keep_the_step(
        self, tool: CampaignBuddy, enter: Callable[[str], None]
    ) -> None:
        enter("G1_town")
        enter("G2_1")

        assert tool.step_view.breadcrumbs.text() == "Act 1 / Clearfell"

    def test_areas_are_ignored_without_a_route(
        self,
        start_tool: StartTool,
        config: ConfigSection[CampaignBuddyConfig],
        enter: Callable[[str], None],
    ) -> None:
        change_options(config, route_file=None)
        tool = start_tool()

        enter("G1_3")

        assert tool.step_view.notes.text() == NO_ROUTE_MESSAGE

    def test_progress_survives_a_restart(
        self, start_tool: StartTool, enter: Callable[[str], None]
    ) -> None:
        start_tool()
        enter("G1_3")

        tool = start_tool()

        assert tool.step_view.breadcrumbs.text() == "Act 1 / Mud Burrow"

    def test_another_route_starts_over(
        self,
        tool: CampaignBuddy,
        config: ConfigSection[CampaignBuddyConfig],
        enter: Callable[[str], None],
        tmp_path: Path,
        data_dir: Path,
    ) -> None:
        enter("G1_3")
        other = tmp_path / "other.json"
        save_route(ROUTE, other)

        change_options(config, route_file=other)

        assert tool.step_view.breadcrumbs.text() == "Act 1 / Clearfell"
        assert load_progress(data_dir / PROGRESS_FILE_NAME).route_file == other

    def test_shorter_route_keeps_the_step_within_it(
        self,
        tool: CampaignBuddy,
        route_file: Path,
        enter: Callable[[str], None],
        qtbot: QtBot,
    ) -> None:
        enter("G1_3")
        shorter = Route(
            name="Short", sections=[Section(name="Act 1", steps=[Step(zone="G1_2")])]
        )

        save_route(shorter, route_file)

        qtbot.waitUntil(
            lambda: tool.step_view.breadcrumbs.text() == "Act 1 / Clearfell"
        )


class TestControls:
    def test_are_shown_only_in_interactive_mode(
        self, tool: CampaignBuddy, overlay: Overlay
    ) -> None:
        assert tool.controls.isHidden()

        overlay.toggle_mode()

        assert not tool.controls.isHidden()

    def test_are_shown_if_started_in_interactive_mode(
        self, start_tool: StartTool, overlay: Overlay
    ) -> None:
        overlay.toggle_mode()

        tool = start_tool()

        assert not tool.controls.isHidden()

    def test_keep_the_panel_as_narrow_as_its_content(
        self, tool: CampaignBuddy, overlay: Overlay, qtbot: QtBot
    ) -> None:
        overlay.show()
        qtbot.waitExposed(overlay.window)

        overlay.toggle_mode()

        frame = overlay.panels[0].frame
        qtbot.waitUntil(lambda: frame.width() == frame.sizeHint().width())

    def test_notes_fill_a_resized_panel(
        self, tool: CampaignBuddy, overlay: Overlay, qtbot: QtBot
    ) -> None:
        overlay.show()
        overlay.toggle_mode()
        qtbot.waitExposed(overlay.window)
        notes = tool.step_view.notes
        default_height = notes.height()

        overlay.restore_panel_sizes({"Campaign Buddy": (600, 600)})

        qtbot.waitUntil(lambda: notes.width() > PANEL_WIDTH)
        assert notes.height() > default_height
        assert tool.controls.width() > PANEL_WIDTH

    def test_icon_buttons_explain_themselves(self, tool: CampaignBuddy) -> None:
        assert tool.controls.previous.toolTip() == "Previous step"
        assert tool.controls.next.toolTip() == "Next step"
        assert tool.controls.edit.toolTip() == "Edit route"

    def test_icon_buttons_have_their_icons(self, tool: CampaignBuddy) -> None:
        for button in (tool.controls.previous, tool.controls.next, tool.controls.edit):
            assert not button.icon().isNull()

    def test_next_and_previous_move_one_step(self, tool: CampaignBuddy) -> None:
        assert not tool.controls.previous.isEnabled()

        tool.controls.next.click()
        tool.controls.next.click()

        assert tool.step_view.breadcrumbs.text() == "Act 2 / Vastiri Outskirts"
        assert not tool.controls.next.isEnabled()

        tool.controls.previous.click()

        assert tool.step_view.breadcrumbs.text() == "Act 1 / Mud Burrow"

    def test_step_list_groups_steps_by_section(self, tool: CampaignBuddy) -> None:
        steps = tool.controls.steps

        assert [steps.itemText(row) for row in range(steps.count())] == [
            "Act 1",
            "  Clearfell",
            "  Mud Burrow",
            "Act 2",
            "  Vastiri Outskirts",
        ]
        assert steps.currentText() == "  Clearfell"

    def test_clicking_a_section_in_the_step_list_does_nothing(
        self, tool: CampaignBuddy, qtbot: QtBot
    ) -> None:
        steps = tool.controls.steps
        steps.show()
        steps.showPopup()
        view = steps.view()
        section = view.visualRect(steps.model().index(3, 0)).center()

        qtbot.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=section)

        assert view.isVisible()
        assert tool.step_view.breadcrumbs.text() == "Act 1 / Clearfell"

    def test_choosing_from_the_step_list_jumps_there(self, tool: CampaignBuddy) -> None:
        tool.controls.steps.activated.emit(4)

        assert tool.step_view.breadcrumbs.text() == "Act 2 / Vastiri Outskirts"
        assert tool.controls.steps.currentText() == "  Vastiri Outskirts"


class TestLevelNotes:
    def test_level_up_shows_the_reached_note(
        self, tool: CampaignBuddy, level_up: Callable[[str, int], None]
    ) -> None:
        assert tool.level_view.isHidden()

        level_up("Exile", 13)

        assert not tool.level_view.isHidden()
        assert tool.level_view.heading.text() == "Level 12"

    def test_only_the_configured_characters_level_ups_count(
        self,
        tool: CampaignBuddy,
        config: ConfigSection[CampaignBuddyConfig],
        level_up: Callable[[str, int], None],
    ) -> None:
        change_options(config, character="Exile")

        level_up("PartyMember", 13)
        assert tool.level_view.isHidden()

        level_up("Exile", 5)
        assert tool.level_view.heading.text() == "Level 5"

    def test_dismissing_hides_the_note_until_the_next_one(
        self, tool: CampaignBuddy, level_up: Callable[[str, int], None]
    ) -> None:
        level_up("Exile", 5)
        assert not tool.controls.dismiss.isHidden()

        tool.controls.dismiss.click()

        assert tool.level_view.isHidden()
        assert tool.controls.dismiss.isHidden()

        level_up("Exile", 12)

        assert tool.level_view.heading.text() == "Level 12"

    def test_dismissing_without_a_note_changes_nothing(
        self, tool: CampaignBuddy, data_dir: Path
    ) -> None:
        tool.controls.dismiss.click()

        assert load_progress(data_dir / PROGRESS_FILE_NAME).dismissed_levels == []

    def test_level_and_dismissed_notes_survive_a_restart(
        self, start_tool: StartTool, level_up: Callable[[str, int], None]
    ) -> None:
        tool = start_tool()
        level_up("Exile", 13)
        tool.controls.dismiss.click()
        level_up("Exile", 14)

        tool = start_tool()

        assert tool.level_view.isHidden()


def editor_panel(overlay: Overlay) -> OverlayPanel:
    (panel,) = [panel for panel in overlay.panels if panel.on_demand]
    return panel


class TestEditRoute:
    def test_editor_is_closed_at_first(
        self, tool: CampaignBuddy, overlay: Overlay
    ) -> None:
        assert not overlay.is_open(editor_panel(overlay))

    def test_opens_the_editor_with_the_followed_route(
        self, tool: CampaignBuddy, overlay: Overlay, route_file: Path
    ) -> None:
        tool.controls.edit.click()

        assert overlay.is_open(editor_panel(overlay))
        assert tool.editor.path == route_file
        assert tool.editor.name.text() == "League start"

    def test_opens_a_new_route_without_a_followed_one(
        self,
        tool: CampaignBuddy,
        config: ConfigSection[CampaignBuddyConfig],
    ) -> None:
        tool.controls.edit.click()
        change_options(config, route_file=None)

        tool.controls.edit.click()

        assert tool.editor.path is None
        assert tool.editor.name.text() == "New route"

    def test_keeps_unsaved_changes_in_the_editor(
        self,
        tool: CampaignBuddy,
        config: ConfigSection[CampaignBuddyConfig],
        qtbot: QtBot,
        tmp_path: Path,
    ) -> None:
        tool.controls.edit.click()
        qtbot.keyClicks(tool.editor.name, "!")
        other = tmp_path / "other.json"
        save_route(ROUTE, other)
        change_options(config, route_file=other)

        tool.controls.edit.click()

        assert tool.editor.name.text() == "League start!"

    def test_can_fix_an_invalid_route(
        self, start_tool: StartTool, route_file: Path
    ) -> None:
        route_file.write_text('{"name": ""}', encoding="utf-8")
        tool = start_tool()

        tool.controls.edit.click()

        assert tool.editor.status.text().startswith("route.json isn't a valid route")

    def test_close_closes_the_editor(
        self, tool: CampaignBuddy, overlay: Overlay
    ) -> None:
        tool.controls.edit.click()

        tool.editor.close_button.click()

        assert not overlay.is_open(editor_panel(overlay))
