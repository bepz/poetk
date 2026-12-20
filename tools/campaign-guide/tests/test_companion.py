from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from poetk_campaign_guide.companion import (
    NO_ROUTE_MESSAGE,
    CampaignGuide,
    CampaignGuideConfig,
)
from poetk_campaign_guide.panel import PANEL_WIDTH
from poetk_campaign_guide.progress import Progress
from poetk_campaign_guide.route import LevelNote, Route, Section, Step, save_route
from PySide6.QtCore import Qt
from pytestqt.qtbot import QtBot

from poetk import OverlayMode, Panel, StateFile
from poetk.testing import ToolTester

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

type StartTool = Callable[[], CampaignGuide]


@pytest.fixture
def route_file(tmp_path: Path) -> Path:
    path = tmp_path / "route.json"
    save_route(ROUTE, path)
    return path


@pytest.fixture
def tester(
    qapp: object, tmp_path: Path, route_file: Path
) -> Iterator[ToolTester[CampaignGuide]]:
    tester = ToolTester(CampaignGuide, tmp_path, tool_id="campaign-guide")
    tester.config = CampaignGuideConfig(route_file=route_file)
    yield tester
    tester.stop()


@pytest.fixture
def data_dir(tester: ToolTester[CampaignGuide]) -> Path:
    return tester.data_dir


@pytest.fixture
def start_tool(tester: ToolTester[CampaignGuide]) -> StartTool:
    """Start the companion, as poetk does. Can start it again, like a restart."""
    return tester.start


@pytest.fixture
def tool(start_tool: StartTool) -> CampaignGuide:
    return start_tool()


@pytest.fixture
def enter(tester: ToolTester[CampaignGuide]) -> Callable[[str], None]:
    """Let the player enter the area with the given id."""
    return lambda area_id: tester.log(
        f'Generating level 2 area "{area_id}" with seed 1'
    )


@pytest.fixture
def level_up(tester: ToolTester[CampaignGuide]) -> Callable[[str, int], None]:
    """Let the named character reach the given level."""
    return lambda character, level: tester.log(
        f": {character} (Ranger) is now level {level}"
    )


def saved_progress(data_dir: Path) -> Progress:
    return StateFile(data_dir / "progress.json", Progress).load()


def change_options(tester: ToolTester[CampaignGuide], **changes: object) -> None:
    tester.config = tester.config.model_copy(update=changes)


class TestRoute:
    def test_shows_the_first_step(self, tool: CampaignGuide) -> None:
        assert tool.step_view.breadcrumbs.text() == "Act 1 / Clearfell"
        assert tool.step_view.notes.text() == "Find the Mud Burrow entrance"
        assert (
            tool.step_view.upcoming.text()
            == "Then: Mud Burrow\nThen: Vastiri Outskirts"
        )

    def test_title_names_the_route(
        self, tool: CampaignGuide, tester: ToolTester[CampaignGuide]
    ) -> None:
        assert tester.panels[0].title == "Campaign Guide (League start)"

    def test_asks_for_a_route_without_one(
        self,
        start_tool: StartTool,
        tester: ToolTester[CampaignGuide],
    ) -> None:
        change_options(tester, route_file=None)

        tool = start_tool()

        assert tool.step_view.notes.text() == NO_ROUTE_MESSAGE
        assert tester.panels[0].title == "Campaign Guide"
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
        tester: ToolTester[CampaignGuide],
        tmp_path: Path,
    ) -> None:
        change_options(tester, route_file=tmp_path / "gone" / "route.json")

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
        self, tool: CampaignGuide, tester: ToolTester[CampaignGuide]
    ) -> None:
        change_options(tester, upcoming_steps=1)

        assert tool.step_view.upcoming.text() == "Then: Mud Burrow"

    def test_reloads_the_route_when_its_file_changes(
        self, tool: CampaignGuide, route_file: Path, qtbot: QtBot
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
        self, tool: CampaignGuide, enter: Callable[[str], None]
    ) -> None:
        enter("G1_3")

        assert tool.step_view.breadcrumbs.text() == "Act 1 / Mud Burrow"

    def test_other_zones_keep_the_step(
        self, tool: CampaignGuide, enter: Callable[[str], None]
    ) -> None:
        enter("G1_town")
        enter("G2_1")

        assert tool.step_view.breadcrumbs.text() == "Act 1 / Clearfell"

    def test_areas_are_ignored_without_a_route(
        self,
        start_tool: StartTool,
        tester: ToolTester[CampaignGuide],
        enter: Callable[[str], None],
    ) -> None:
        change_options(tester, route_file=None)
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
        tool: CampaignGuide,
        tester: ToolTester[CampaignGuide],
        enter: Callable[[str], None],
        tmp_path: Path,
        data_dir: Path,
    ) -> None:
        enter("G1_3")
        other = tmp_path / "other.json"
        save_route(ROUTE, other)

        change_options(tester, route_file=other)

        assert tool.step_view.breadcrumbs.text() == "Act 1 / Clearfell"
        assert saved_progress(data_dir).route_file == other

    def test_shorter_route_keeps_the_step_within_it(
        self,
        tool: CampaignGuide,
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
        self, tool: CampaignGuide, tester: ToolTester[CampaignGuide]
    ) -> None:
        assert tool.controls.isHidden()

        tester.mode = OverlayMode.INTERACTIVE

        assert not tool.controls.isHidden()

    def test_are_shown_if_started_in_interactive_mode(
        self, start_tool: StartTool, tester: ToolTester[CampaignGuide]
    ) -> None:
        tester.mode = OverlayMode.INTERACTIVE

        tool = start_tool()

        assert not tool.controls.isHidden()

    def test_keep_the_panel_as_narrow_as_its_content(
        self, tool: CampaignGuide, tester: ToolTester[CampaignGuide], qtbot: QtBot
    ) -> None:
        tester.show()

        tester.mode = OverlayMode.INTERACTIVE

        frame = tester.frame(tester.panels[0])
        qtbot.waitUntil(lambda: frame.width() == frame.sizeHint().width())

    def test_notes_fill_a_resized_panel(
        self, tool: CampaignGuide, tester: ToolTester[CampaignGuide], qtbot: QtBot
    ) -> None:
        tester.show()
        tester.mode = OverlayMode.INTERACTIVE
        notes = tool.step_view.notes
        default_height = notes.height()

        tester.resize(tester.panels[0], (600, 600))

        qtbot.waitUntil(lambda: notes.width() > PANEL_WIDTH)
        assert notes.height() > default_height
        assert tool.controls.width() > PANEL_WIDTH

    def test_icon_buttons_explain_themselves(self, tool: CampaignGuide) -> None:
        assert tool.controls.previous.toolTip() == "Previous step"
        assert tool.controls.next.toolTip() == "Next step"
        assert tool.controls.edit.toolTip() == "Edit route"
        assert tool.controls.start_over.toolTip().startswith("Start over")

    def test_icon_buttons_have_their_icons(self, tool: CampaignGuide) -> None:
        controls = tool.controls
        for button in (controls.previous, controls.next, controls.start_over):
            assert not button.icon().isNull()
        assert not controls.edit.icon().isNull()

    def test_next_and_previous_move_one_step(self, tool: CampaignGuide) -> None:
        assert not tool.controls.previous.isEnabled()

        tool.controls.next.click()
        tool.controls.next.click()

        assert tool.step_view.breadcrumbs.text() == "Act 2 / Vastiri Outskirts"
        assert not tool.controls.next.isEnabled()

        tool.controls.previous.click()

        assert tool.step_view.breadcrumbs.text() == "Act 1 / Mud Burrow"

    def test_step_list_groups_steps_by_section(self, tool: CampaignGuide) -> None:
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
        self, tool: CampaignGuide, qtbot: QtBot
    ) -> None:
        steps = tool.controls.steps
        steps.show()
        steps.showPopup()
        view = steps.view()
        section = view.visualRect(steps.model().index(3, 0)).center()

        qtbot.mouseClick(view.viewport(), Qt.MouseButton.LeftButton, pos=section)

        assert view.isVisible()
        assert tool.step_view.breadcrumbs.text() == "Act 1 / Clearfell"

    def test_choosing_from_the_step_list_jumps_there(self, tool: CampaignGuide) -> None:
        tool.controls.steps.activated.emit(4)

        assert tool.step_view.breadcrumbs.text() == "Act 2 / Vastiri Outskirts"
        assert tool.controls.steps.currentText() == "  Vastiri Outskirts"


def level_headings(tool: CampaignGuide) -> list[str]:
    return [heading.text() for heading, _ in tool.level_view.notes]


class TestLevelNotes:
    def test_level_up_shows_every_reached_note(
        self, tool: CampaignGuide, level_up: Callable[[str, int], None]
    ) -> None:
        assert tool.level_view.isHidden()

        level_up("Exile", 13)

        assert not tool.level_view.isHidden()
        assert level_headings(tool) == ["Level 5", "Level 12"]

    def test_only_the_configured_characters_level_ups_count(
        self,
        tool: CampaignGuide,
        tester: ToolTester[CampaignGuide],
        level_up: Callable[[str, int], None],
    ) -> None:
        change_options(tester, character="Exile")

        level_up("PartyMember", 13)
        assert tool.level_view.isHidden()

        level_up("Exile", 5)
        assert level_headings(tool) == ["Level 5"]

    def test_dismissing_hides_the_notes_until_the_next_one(
        self, tool: CampaignGuide, level_up: Callable[[str, int], None]
    ) -> None:
        level_up("Exile", 5)
        assert not tool.controls.dismiss.isHidden()

        tool.controls.dismiss.click()

        assert tool.level_view.isHidden()
        assert tool.controls.dismiss.isHidden()

        level_up("Exile", 12)

        assert level_headings(tool) == ["Level 12"]

    def test_dismissing_without_notes_changes_nothing(
        self, tool: CampaignGuide, data_dir: Path
    ) -> None:
        tool.controls.dismiss.click()

        assert saved_progress(data_dir).dismissed_levels == []

    def test_dismiss_hotkey_hides_the_notes(
        self,
        tool: CampaignGuide,
        tester: ToolTester[CampaignGuide],
        level_up: Callable[[str, int], None],
    ) -> None:
        change_options(tester, dismiss_hotkey="Ctrl+F3")
        level_up("Exile", 13)

        tester.hotkeys.press("Ctrl+F3")

        assert tool.level_view.isHidden()

    def test_level_and_dismissed_notes_survive_a_restart(
        self, start_tool: StartTool, level_up: Callable[[str, int], None]
    ) -> None:
        tool = start_tool()
        level_up("Exile", 13)
        tool.controls.dismiss.click()
        level_up("Exile", 14)

        tool = start_tool()

        assert tool.level_view.isHidden()


class TestStartingOver:
    @pytest.fixture
    def played(
        self, tool: CampaignGuide, level_up: Callable[[str, int], None]
    ) -> CampaignGuide:
        """The companion after a while: at step 2, notes dismissed at level 13."""
        tool.controls.next.click()
        level_up("Exile", 13)
        tool.controls.dismiss.click()
        return tool

    def assert_at_the_start(self, tool: CampaignGuide, data_dir: Path) -> None:
        assert tool.step_view.breadcrumbs.text() == "Act 1 / Clearfell"
        assert saved_progress(data_dir).level is None
        assert saved_progress(data_dir).dismissed_levels == []

    def test_button_starts_over(self, played: CampaignGuide, data_dir: Path) -> None:
        played.controls.start_over.click()

        self.assert_at_the_start(played, data_dir)

    def test_a_new_character_starts_over(
        self,
        played: CampaignGuide,
        data_dir: Path,
        enter: Callable[[str], None],
        level_up: Callable[[str, int], None],
    ) -> None:
        enter("G4_town")

        enter("G1_1")

        self.assert_at_the_start(played, data_dir)
        level_up("Newbie", 5)
        assert level_headings(played) == ["Level 5"]

    def test_the_riverbank_again_keeps_the_progress(
        self,
        tool: CampaignGuide,
        enter: Callable[[str], None],
        level_up: Callable[[str, int], None],
    ) -> None:
        enter("G1_1")
        level_up("Newbie", 5)

        enter("G1_1")

        assert level_headings(tool) == ["Level 5"]

    def test_start_over_is_off_without_a_route(
        self, tester: ToolTester[CampaignGuide], tool: CampaignGuide
    ) -> None:
        change_options(tester, route_file=None)

        assert not tool.controls.start_over.isEnabled()


class TestHotkeys:
    def test_next_and_previous_step_hotkeys_move_within_the_route(
        self, tool: CampaignGuide, tester: ToolTester[CampaignGuide]
    ) -> None:
        change_options(
            tester, next_step_hotkey="Ctrl+F1", previous_step_hotkey="Ctrl+F2"
        )

        for _ in range(3):
            tester.hotkeys.press("Ctrl+F1")
        assert tool.step_view.breadcrumbs.text() == "Act 2 / Vastiri Outskirts"

        tester.hotkeys.press("Ctrl+F2")
        assert tool.step_view.breadcrumbs.text() == "Act 1 / Mud Burrow"

    def test_other_tools_move_and_dismiss_without_keys(
        self,
        tool: CampaignGuide,
        tester: ToolTester[CampaignGuide],
        level_up: Callable[[str, int], None],
    ) -> None:
        tester.run_action("next_step_hotkey")
        assert tool.step_view.breadcrumbs.text() == "Act 1 / Mud Burrow"

        tester.run_action("previous_step_hotkey")
        assert tool.step_view.breadcrumbs.text() != "Act 1 / Mud Burrow"

        level_up("Exile", 13)
        tester.run_action("dismiss_hotkey")
        assert tool.level_view.isHidden()

    def test_step_hotkeys_do_nothing_without_a_route(
        self, tool: CampaignGuide, tester: ToolTester[CampaignGuide], data_dir: Path
    ) -> None:
        change_options(tester, route_file=None, next_step_hotkey="Ctrl+F1")

        tester.hotkeys.press("Ctrl+F1")

        assert saved_progress(data_dir).step == 0

    def test_tells_when_a_hotkey_is_taken(
        self, tool: CampaignGuide, tester: ToolTester[CampaignGuide]
    ) -> None:
        assert tool.hotkey_status.isHidden()

        change_options(tester, next_step_hotkey="Ctrl+Shift+Space")

        assert not tool.hotkey_status.isHidden()
        assert tool.hotkey_status.text().startswith("Next step hotkey: ")

    def test_a_new_hotkey_replaces_the_old_one(
        self, tool: CampaignGuide, tester: ToolTester[CampaignGuide]
    ) -> None:
        change_options(tester, next_step_hotkey="Ctrl+F1")

        change_options(tester, next_step_hotkey="Ctrl+F5")

        assert list(tester.hotkeys.handlers) == ["Ctrl+F5"]

    def test_other_options_keep_the_hotkeys(
        self, tool: CampaignGuide, tester: ToolTester[CampaignGuide]
    ) -> None:
        change_options(tester, next_step_hotkey="Ctrl+F1")

        change_options(tester, upcoming_steps=1)

        assert list(tester.hotkeys.handlers) == ["Ctrl+F1"]


class TestXpWarning:
    @pytest.fixture
    def enter_level(
        self, tester: ToolTester[CampaignGuide]
    ) -> Callable[[str, int], None]:
        """Let the player enter the area with the given id and area level."""
        return lambda area_id, level: tester.log(
            f'Generating level {level} area "{area_id}" with seed 1'
        )

    @pytest.mark.parametrize(
        ("character_level", "area_level", "warning"),
        [
            (5, 8, ""),
            (5, 9, "Area level 9, 4 above yours: less XP"),
            (20, 2, "Area level 2, 18 below yours: less XP"),
        ],
    )
    def test_warns_when_the_area_gives_less_experience(
        self,
        tool: CampaignGuide,
        level_up: Callable[[str, int], None],
        enter_level: Callable[[str, int], None],
        character_level: int,
        area_level: int,
        warning: str,
    ) -> None:
        level_up("Exile", character_level)

        enter_level("G1_3", area_level)

        assert tool.xp_warning.text() == warning
        assert tool.xp_warning.isHidden() == (not warning)

    def test_leveling_up_ends_the_warning(
        self,
        tool: CampaignGuide,
        level_up: Callable[[str, int], None],
        enter_level: Callable[[str, int], None],
    ) -> None:
        level_up("Exile", 5)
        enter_level("G1_3", 9)

        level_up("Exile", 6)

        assert tool.xp_warning.isHidden()

    @pytest.mark.parametrize(
        "area_id",
        [
            "G1_town",  # Towns have no monsters.
            "HideoutFelled",  # Not a campaign zone.
        ],
    )
    def test_no_warning_outside_the_campaigns_fights(
        self,
        tool: CampaignGuide,
        level_up: Callable[[str, int], None],
        enter_level: Callable[[str, int], None],
        area_id: str,
    ) -> None:
        level_up("Exile", 2)

        enter_level(area_id, 15)

        assert tool.xp_warning.isHidden()

    def test_no_warning_before_the_level_is_known(
        self, tool: CampaignGuide, enter_level: Callable[[str, int], None]
    ) -> None:
        enter_level("G1_3", 30)

        assert tool.xp_warning.isHidden()

    def test_no_warning_when_turned_off(
        self,
        tool: CampaignGuide,
        tester: ToolTester[CampaignGuide],
        level_up: Callable[[str, int], None],
        enter_level: Callable[[str, int], None],
    ) -> None:
        level_up("Exile", 5)
        enter_level("G1_3", 30)

        change_options(tester, xp_warning=False)

        assert tool.xp_warning.isHidden()


def editor_panel(tester: ToolTester[CampaignGuide]) -> Panel:
    return next(panel for panel in tester.panels if panel.key == "editor")


class TestEditRoute:
    def test_editor_is_closed_at_first(
        self, tool: CampaignGuide, tester: ToolTester[CampaignGuide]
    ) -> None:
        assert not editor_panel(tester).is_open

    def test_opens_the_editor_with_the_followed_route(
        self, tool: CampaignGuide, tester: ToolTester[CampaignGuide], route_file: Path
    ) -> None:
        tool.controls.edit.click()

        assert editor_panel(tester).is_open
        assert tool.editor.path == route_file
        assert tool.editor.name.text() == "League start"

    def test_opens_a_new_route_without_a_followed_one(
        self,
        tool: CampaignGuide,
        tester: ToolTester[CampaignGuide],
    ) -> None:
        tool.controls.edit.click()
        change_options(tester, route_file=None)

        tool.controls.edit.click()

        assert tool.editor.path is None
        assert tool.editor.name.text() == "New route"

    def test_keeps_unsaved_changes_in_the_editor(
        self,
        tool: CampaignGuide,
        tester: ToolTester[CampaignGuide],
        qtbot: QtBot,
        tmp_path: Path,
    ) -> None:
        tool.controls.edit.click()
        qtbot.keyClicks(tool.editor.name, "!")
        other = tmp_path / "other.json"
        save_route(ROUTE, other)
        change_options(tester, route_file=other)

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
        self, tool: CampaignGuide, tester: ToolTester[CampaignGuide]
    ) -> None:
        tool.controls.edit.click()

        close_handler = editor_panel(tester).close_handler
        assert close_handler is not None
        close_handler()

        assert not editor_panel(tester).is_open


def test_panels_have_their_icons(
    tool: CampaignGuide, tester: ToolTester[CampaignGuide]
) -> None:
    icons = [panel.icon for panel in tester.panels]

    assert len(icons) == 2
    assert all(icon is not None and icon.is_file() for icon in icons)
