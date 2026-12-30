from collections.abc import Callable
from pathlib import Path

import pytest
from poetk_session_stats import SessionStatsTool
from pydantic import BaseModel, Field
from PySide6.QtCore import QSize
from PySide6.QtGui import QScreen
from PySide6.QtWidgets import QWidget
from pytestqt.qtbot import QtBot

from poetk.client_log import AreaGenerated, ClientLog
from poetk.config import ConfigSection, ConfigStore
from poetk.hotkeys import Hotkey, HotkeyError
from poetk.leagues import League, PlayedLeague
from poetk.overlay import Overlay, OverlayMode
from poetk.prices import Prices
from poetk.radial_menu import RadialItem
from poetk.tool import ToolContext, discover_tools


class SampleConfig(BaseModel):
    greeting: str = "Hello, exile"
    reset_hotkey: Hotkey | None = Field(default=None, title="Start over")


@pytest.fixture
def config(config_store: ConfigStore) -> ConfigSection[SampleConfig]:
    section = config_store.register("tools.sample", SampleConfig)
    config_store.load()
    return section


@pytest.fixture
def data_dir(tool_data_root: Path) -> Path:
    return tool_data_root / "sample"


class FakeHotkeys:
    """Hotkeys that the test presses."""

    def __init__(self) -> None:
        self.handlers: dict[str, Callable[[], None]] = {}

    def add(self, shortcut: str, handler: Callable[[], None]) -> Callable[[], None]:
        self.handlers[shortcut] = handler

        def remove() -> None:
            self.handlers.pop(shortcut, None)

        return remove


@pytest.fixture
def hotkeys() -> FakeHotkeys:
    return FakeHotkeys()


@pytest.fixture
def context(
    config: ConfigSection[SampleConfig],
    client_log: ClientLog,
    overlay: Overlay,
    data_dir: Path,
    hotkeys: FakeHotkeys,
) -> ToolContext[SampleConfig]:
    return ToolContext(
        "Sample",
        config,
        client_log,
        overlay,
        tool_id="sample",
        data_dir=data_dir,
        hotkeys=hotkeys,
    )


def test_discover_tools_finds_builtin_tools() -> None:
    assert discover_tools()["session-stats"] is SessionStatsTool


class TestToolContext:
    def test_config_returns_current_values(
        self, context: ToolContext[SampleConfig], config: ConfigSection[SampleConfig]
    ) -> None:
        config.update(SampleConfig(greeting="Stay a while"))

        assert context.config.greeting == "Stay a while"

    def test_data_dir_is_created_on_first_access(
        self, context: ToolContext[SampleConfig], data_dir: Path
    ) -> None:
        assert not data_dir.exists()

        assert context.data_dir == data_dir
        assert data_dir.is_dir()

    def test_state_files_live_in_the_data_dir(
        self, context: ToolContext[SampleConfig], data_dir: Path
    ) -> None:
        context.state_file(SampleConfig).save(SampleConfig(greeting="Saved"))
        context.state_file(SampleConfig, "other").save(SampleConfig())

        assert (data_dir / "state.json").is_file()
        assert (data_dir / "other.json").is_file()
        assert context.state_file(SampleConfig).load().greeting == "Saved"

    def test_data_dir_is_kept_when_closed(
        self, context: ToolContext[SampleConfig], data_dir: Path
    ) -> None:
        (context.data_dir / "state.json").write_text("{}")

        context._close()

        assert (data_dir / "state.json").read_text() == "{}"

    def test_panel_is_created_once_with_tool_name(
        self, context: ToolContext[SampleConfig], overlay: Overlay
    ) -> None:
        panel = context.panel

        assert context.panel is panel
        [shown] = overlay.panels
        assert context._owns(shown)
        assert shown.id == "sample"
        assert panel.title == context.name == "Sample"

    def test_subscribe_forwards_client_log_events(
        self,
        context: ToolContext[SampleConfig],
        client_log: ClientLog,
        write_log: Callable[[str], None],
    ) -> None:
        areas: list[AreaGenerated] = []
        context.subscribe(AreaGenerated, areas.append)

        write_log('Generating level 32 area "G2_12_2" with seed 348206764')
        client_log.poll()

        assert [area.area_id for area in areas] == ["G2_12_2"]

    def test_past_events_come_from_the_client_log(
        self,
        context: ToolContext[SampleConfig],
        client_log: ClientLog,
        write_log: Callable[[str], None],
    ) -> None:
        write_log('Generating level 32 area "G2_12_2" with seed 348206764')
        client_log.poll()

        areas = context.read_past_events(AreaGenerated, containing="Generating")

        assert [area.area_id for area in areas] == ["G2_12_2"]

    def test_close_removes_panel_and_subscriptions(
        self,
        context: ToolContext[SampleConfig],
        config: ConfigSection[SampleConfig],
        client_log: ClientLog,
        overlay: Overlay,
        write_log: Callable[[str], None],
    ) -> None:
        areas: list[AreaGenerated] = []
        modes: list[OverlayMode] = []
        configs: list[SampleConfig] = []
        context.subscribe(AreaGenerated, areas.append)
        context.on_mode_changed(modes.append)
        context.on_config_changed(configs.append)
        _ = context.panel

        context._close()
        write_log('Generating level 32 area "G2_12_2" with seed 348206764')
        client_log.poll()
        overlay.toggle_mode()
        config.update(SampleConfig(greeting="Too late"))

        assert overlay.panels == []
        assert areas == []
        assert modes == []
        assert configs == []

    def test_add_hotkey_calls_handler_on_press(
        self, context: ToolContext[SampleConfig], hotkeys: FakeHotkeys
    ) -> None:
        presses: list[None] = []

        context.add_hotkey("Ctrl+F1", lambda: presses.append(None))
        hotkeys.handlers["Ctrl+F1"]()

        assert presses == [None]

    def test_removed_hotkey_is_gone(
        self, context: ToolContext[SampleConfig], hotkeys: FakeHotkeys
    ) -> None:
        remove = context.add_hotkey("Ctrl+F1", lambda: None)

        remove()

        assert hotkeys.handlers == {}

    def test_close_removes_hotkeys(
        self, context: ToolContext[SampleConfig], hotkeys: FakeHotkeys
    ) -> None:
        context.add_hotkey("Ctrl+F1", lambda: None)

        context._close()

        assert hotkeys.handlers == {}

    def test_add_hotkey_fails_without_hotkeys(
        self,
        config: ConfigSection[SampleConfig],
        client_log: ClientLog,
        overlay: Overlay,
        data_dir: Path,
    ) -> None:
        context = ToolContext(
            "Sample", config, client_log, overlay, tool_id="sample", data_dir=data_dir
        )

        with pytest.raises(HotkeyError, match="aren't available"):
            context.add_hotkey("Ctrl+F1", lambda: None)

    def test_actions_do_what_a_hotkey_without_a_key_does(
        self, context: ToolContext[SampleConfig]
    ) -> None:
        runs: list[None] = []

        context.add_action("reset_hotkey", lambda: runs.append(None))

        [action] = context.actions
        assert (action.id, action.tool) == ("sample.reset_hotkey", "Sample")
        assert action.title == "Start over"
        action.run()
        assert runs == [None]

    def test_actions_need_an_option(self, context: ToolContext[SampleConfig]) -> None:
        with pytest.raises(ValueError, match="Sample has no option 'other_hotkey'"):
            context.add_action("other_hotkey", lambda: None)

    def test_close_removes_actions(self, context: ToolContext[SampleConfig]) -> None:
        context.add_action("reset_hotkey", lambda: None)

        context._close()

        assert context.actions == []

    def test_league_is_the_one_the_user_plays_in(
        self,
        config: ConfigSection[SampleConfig],
        client_log: ClientLog,
        overlay: Overlay,
        data_dir: Path,
    ) -> None:
        played = PlayedLeague()
        context = ToolContext(
            "Sample",
            config,
            client_log,
            overlay,
            tool_id="sample",
            data_dir=data_dir,
            league=played,
        )
        standard, hardcore = (League(id=name, name=name) for name in ("Std", "HC"))
        changes: list[League] = []
        context.on_league_changed(changes.append)

        played.league = standard
        assert context.league == standard

        context._close()
        played.league = hardcore
        assert changes == [standard]

    def test_prices_are_those_that_poetk_shares(
        self,
        config: ConfigSection[SampleConfig],
        client_log: ClientLog,
        overlay: Overlay,
        data_dir: Path,
    ) -> None:
        played = PlayedLeague()
        prices = Prices(played, data_dir / "prices")
        context = ToolContext(
            "Sample",
            config,
            client_log,
            overlay,
            tool_id="sample",
            data_dir=data_dir,
            league=played,
            prices=prices,
        )
        changes: list[League] = []
        context.on_prices_changed(lambda: changes.append(prices.league))
        standard, hardcore = (League(id=name, name=name) for name in ("Std", "HC"))

        played.league = standard
        assert context.prices is prices

        context._close()
        played.league = hardcore
        assert changes == [standard]
        prices.close()

    def test_without_shared_prices_a_tool_has_its_own_until_it_stops(
        self, context: ToolContext[SampleConfig]
    ) -> None:
        own = context.prices
        assert context.prices is own
        assert own.league == context.league

        context._close()

        assert context.prices is not own
        context._close()

    def test_grab_screen_pictures_the_screen_the_overlay_covers(
        self,
        context: ToolContext[SampleConfig],
        overlay: Overlay,
        other_screen: QScreen,
    ) -> None:
        overlay.screen = other_screen

        assert context.grab_screen().size() == QSize(640, 480)

    def test_grab_screen_pictures_a_part_of_the_screen(
        self, context: ToolContext[SampleConfig]
    ) -> None:
        assert context.grab_screen((10, 20, 30, 40)).size() == QSize(30, 40)

    def test_action_changes_reach_handlers(
        self, context: ToolContext[SampleConfig]
    ) -> None:
        counts: list[int] = []
        cancel = context.on_actions_changed(lambda: counts.append(len(context.actions)))

        remove = context.add_action("reset_hotkey", lambda: None)
        remove()
        cancel()
        context.add_action("reset_hotkey", lambda: None)

        assert counts == [1, 0]

    def test_subscriptions_can_be_cancelled_early(
        self,
        context: ToolContext[SampleConfig],
        config: ConfigSection[SampleConfig],
        client_log: ClientLog,
        overlay: Overlay,
        write_log: Callable[[str], None],
    ) -> None:
        areas: list[AreaGenerated] = []
        modes: list[OverlayMode] = []
        configs: list[SampleConfig] = []
        cancels = [
            context.subscribe(AreaGenerated, areas.append),
            context.on_mode_changed(modes.append),
            context.on_config_changed(configs.append),
        ]

        for cancel in cancels:
            cancel()
            cancel()
        write_log('Generating level 32 area "G2_12_2" with seed 348206764')
        client_log.poll()
        overlay.toggle_mode()
        config.update(SampleConfig(greeting="Too late"))
        context._close()

        assert (areas, modes, configs) == ([], [], [])

    def test_mode_is_the_overlays_current_mode(
        self, context: ToolContext[SampleConfig], overlay: Overlay
    ) -> None:
        assert context.mode is OverlayMode.PASSIVE

        overlay.toggle_mode()

        assert context.mode is OverlayMode.INTERACTIVE

    def test_game_focus_changes_reach_handlers(
        self, context: ToolContext[SampleConfig], overlay: Overlay
    ) -> None:
        focus: list[bool] = []
        context.on_game_focus_changed(focus.append)
        assert context.game_focused

        overlay.game_focused = False
        overlay.game_focused = False
        overlay.game_focused = True
        context._close()
        overlay.game_focused = False

        assert focus == [False, True]

    def test_config_change_handlers_receive_new_values(
        self, context: ToolContext[SampleConfig], config: ConfigSection[SampleConfig]
    ) -> None:
        configs: list[SampleConfig] = []
        context.on_config_changed(configs.append)

        config.update(SampleConfig(greeting="Stay a while"))

        assert configs == [SampleConfig(greeting="Stay a while")]

    def test_extra_panels_are_named_after_the_tool(
        self, context: ToolContext[SampleConfig], overlay: Overlay
    ) -> None:
        editor = context.add_panel("editor", "Sample editor")

        [shown] = overlay.panels
        assert editor.title == "Sample editor"
        assert shown.id == "sample.editor"
        assert not shown.on_demand

    def test_extra_panels_can_be_temporary(
        self, context: ToolContext[SampleConfig], overlay: Overlay
    ) -> None:
        context.add_panel("check", "Sample check", temporary=True)

        [shown] = overlay.panels
        assert shown.temporary

    def test_panels_lists_the_main_panel_first(
        self, context: ToolContext[SampleConfig]
    ) -> None:
        assert context.panels == []
        editor = context.add_panel("editor", "Sample editor")
        main = context.panel

        assert context.panels == [main, editor]

    def test_owns_only_its_panels(
        self, context: ToolContext[SampleConfig], overlay: Overlay
    ) -> None:
        other = overlay.add_panel("Other tool")
        _ = context.panel

        assert [context._owns(panel) for panel in overlay.panels] == [False, True]
        assert not context._owns(other)

    def test_close_removes_radial_menus(
        self, context: ToolContext[SampleConfig]
    ) -> None:
        menu = context.add_radial_menu([RadialItem("Town")], lambda item: None)
        menu.open()

        context._close()

        assert not menu.is_open

    def test_close_stops_timers(self, context: ToolContext[SampleConfig]) -> None:
        timer = context.add_timer(60, lambda: None)
        timer.start()

        context._close()

        assert not timer.is_running

    def test_close_stops_file_watchers(
        self, context: ToolContext[SampleConfig], tmp_path: Path, qtbot: QtBot
    ) -> None:
        changes: list[None] = []
        note = tmp_path / "note.md"
        note.write_text("first", encoding="utf-8")
        watcher = context.add_file_watcher(lambda: changes.append(None))
        watcher.paths = [note]

        context._close()
        note.write_text("second", encoding="utf-8")

        qtbot.wait(300)
        assert changes == []

    def test_radial_menus_can_be_removed_before_closing(
        self, context: ToolContext[SampleConfig]
    ) -> None:
        menu = context.add_radial_menu([RadialItem("Town")], lambda item: None)
        menu.open()

        context.remove_radial_menu(menu)
        context._close()

        assert not menu.is_open

    def test_close_removes_layers(
        self, context: ToolContext[SampleConfig], overlay: Overlay
    ) -> None:
        context.add_layer(QWidget())
        assert len(overlay.layers) == 1

        context._close()

        assert overlay.layers == []

    def test_close_removes_extra_panels(
        self, context: ToolContext[SampleConfig], overlay: Overlay
    ) -> None:
        _ = context.panel
        context.add_panel("editor", "Sample editor", on_demand=True)

        context._close()

        assert overlay.panels == []

    def test_remove_panel_removes_only_that_panel(
        self, context: ToolContext[SampleConfig], overlay: Overlay
    ) -> None:
        main = context.panel
        first = context.add_panel("note-1", "Note")
        second = context.add_panel("note-2", "Note")

        context.remove_panel(first)

        assert context.panels == [main, second]
        assert [panel.id for panel in overlay.panels] == ["sample", "sample.note-2"]
        context._close()
        assert overlay.panels == []

    def test_only_added_panels_can_be_removed(
        self, context: ToolContext[SampleConfig], overlay: Overlay
    ) -> None:
        main = context.panel

        with pytest.raises(ValueError):
            context.remove_panel(main)
        assert overlay.panels != []

    def test_close_without_panel_leaves_overlay_untouched(
        self, context: ToolContext[SampleConfig], overlay: Overlay
    ) -> None:
        other = overlay.add_panel("Other tool")

        context._close()

        assert overlay.panels == [other]
