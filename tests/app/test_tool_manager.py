import json
import logging
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel

from poetk import Hotkey, NoConfig, Tool
from poetk.app.global_config import GlobalConfig
from poetk.app.hotkey import GlobalHotkeys
from poetk.app.tool_manager import ToolManager
from poetk.client_log import ClientLog
from poetk.config import ConfigStore
from poetk.leagues import League
from poetk.overlay import Overlay
from tests.app.conftest import FakeHotkeyBackend

ALL_ENABLED = GlobalConfig()


@pytest.fixture
def manager(
    config_store: ConfigStore,
    client_log: ClientLog,
    overlay: Overlay,
    sample_tools: dict[str, type[Tool[Any]]],
    tool_data_root: Path,
) -> ToolManager:
    return ToolManager(config_store, client_log, overlay, sample_tools, tool_data_root)


def test_registers_a_section_per_tool(
    manager: ToolManager, counter_config: type[BaseModel]
) -> None:
    section = manager.sections["counter"]

    assert section.name == "tools.counter"
    assert section.model is counter_config
    assert manager.tool_id_of(section) == "counter"
    assert manager.name("counter") == "Counter"


def test_sync_starts_enabled_tools(manager: ToolManager, overlay: Overlay) -> None:
    manager.sync(ALL_ENABLED)

    assert manager.running == {"counter"}
    assert [panel.title for panel in overlay.panels] == ["Counter"]


def test_started_tools_are_logged(
    manager: ToolManager, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.INFO):
        manager.sync(ALL_ENABLED)

    assert "Tool 'counter' started." in caplog.text


def test_finds_the_tool_of_a_panel(manager: ToolManager, overlay: Overlay) -> None:
    manager.sync(ALL_ENABLED)

    assert manager.tool_of_panel(overlay.panels[0]) == "counter"


def test_panels_of_no_tool_have_no_tool(manager: ToolManager, overlay: Overlay) -> None:
    manager.sync(ALL_ENABLED)

    assert manager.tool_of_panel(overlay.add_panel("Other")) is None


def test_sync_stops_disabled_tools(manager: ToolManager, overlay: Overlay) -> None:
    manager.sync(ALL_ENABLED)

    manager.sync(GlobalConfig(enabled_tools={"counter": False}))

    assert manager.running == set()
    assert overlay.panels == []


def test_sync_skips_tools_with_invalid_options(
    manager: ToolManager, config_store: ConfigStore
) -> None:
    config_store.path.write_text(json.dumps({"tools": {"counter": {"step": 99}}}))
    config_store.load()

    manager.sync(ALL_ENABLED)

    assert manager.running == set()


def test_stop_all_stops_every_tool(manager: ToolManager, overlay: Overlay) -> None:
    manager.sync(ALL_ENABLED)

    manager.stop_all()

    assert manager.running == set()
    assert overlay.panels == []


def test_tool_failing_to_start_is_skipped_and_cleaned_up(
    config_store: ConfigStore,
    client_log: ClientLog,
    overlay: Overlay,
    broken_tool: type[Tool[Any]],
    caplog: pytest.LogCaptureFixture,
    tool_data_root: Path,
) -> None:
    manager = ToolManager(
        config_store, client_log, overlay, {"broken": broken_tool}, tool_data_root
    )

    manager.sync(ALL_ENABLED)

    assert manager.running == set()
    assert overlay.panels == []
    assert "Tool 'broken' failed to start." in caplog.text


def test_each_tool_gets_its_own_data_dir(
    config_store: ConfigStore,
    client_log: ClientLog,
    overlay: Overlay,
    data_tool: type[Tool[Any]],
    tool_data_root: Path,
) -> None:
    manager = ToolManager(
        config_store, client_log, overlay, {"data": data_tool}, tool_data_root
    )

    manager.sync(ALL_ENABLED)

    assert (tool_data_root / "data" / "started").is_file()


def test_tools_add_hotkeys_until_they_stop(
    config_store: ConfigStore,
    client_log: ClientLog,
    overlay: Overlay,
    hotkey_tool: type[Tool[Any]],
    tool_data_root: Path,
    hotkey_backends: list[FakeHotkeyBackend],
) -> None:
    manager = ToolManager(
        config_store,
        client_log,
        overlay,
        {"hotkey": hotkey_tool},
        tool_data_root,
        GlobalHotkeys(),
    )
    manager.sync(ALL_ENABLED)
    [backend] = hotkey_backends

    backend.press("Ctrl+F1")
    assert overlay.panels[0].title == "Pressed 1"

    manager.stop_all()
    assert backend.shortcuts == {}


class ToolWithoutOptions(Tool):
    name = "Without options"

    def start(self) -> None:
        self.context.panel.add_label("running")


def test_tool_without_options_runs(
    config_store: ConfigStore,
    client_log: ClientLog,
    overlay: Overlay,
    tool_data_root: Path,
) -> None:
    manager = ToolManager(
        config_store, client_log, overlay, {"plain": ToolWithoutOptions}, tool_data_root
    )

    manager.sync(ALL_ENABLED)

    assert manager.running == {"plain"}
    assert manager.sections["plain"].model is NoConfig


class FailingStopTool(Tool[NoConfig]):
    name = "Failing stop"
    config_model = NoConfig

    def start(self) -> None:
        self.context.panel.add_label("running")

    def stop(self) -> None:
        raise RuntimeError("cannot stop")


def test_tool_failing_to_stop_is_still_cleaned_up(
    config_store: ConfigStore,
    client_log: ClientLog,
    overlay: Overlay,
    caplog: pytest.LogCaptureFixture,
    tool_data_root: Path,
) -> None:
    manager = ToolManager(
        config_store, client_log, overlay, {"stop": FailingStopTool}, tool_data_root
    )
    manager.sync(ALL_ENABLED)

    manager.stop_all()

    assert manager.running == set()
    assert overlay.panels == []
    assert "Tool 'stop' failed to stop cleanly." in caplog.text


class ResetConfig(BaseModel):
    reset_hotkey: Hotkey | None = None


class ResetTool(Tool[ResetConfig]):
    name = "Reset"
    config_model = ResetConfig

    def start(self) -> None:
        self.context.add_action("reset_hotkey", lambda: None)


class ActionListTool(Tool):
    """Shows the actions of all tools in its panel's title."""

    name = "Action list"

    def start(self) -> None:
        self.context.on_actions_changed(self._show)
        self._show()

    def _show(self) -> None:
        ids = [action.id for action in self.context.actions]
        self.context.panel.title = ", ".join(ids)


def test_tools_see_the_actions_of_running_tools(
    config_store: ConfigStore,
    client_log: ClientLog,
    overlay: Overlay,
    tool_data_root: Path,
) -> None:
    manager = ToolManager(
        config_store,
        client_log,
        overlay,
        {"list": ActionListTool, "reset": ResetTool},
        tool_data_root,
    )

    manager.sync(ALL_ENABLED)
    assert overlay.panels[0].title == "reset.reset_hotkey"

    manager.sync(GlobalConfig(enabled_tools={"reset": False}))
    assert overlay.panels[0].title == ""


class LeagueTool(Tool):
    """Has the league as the title of its panel."""

    name = "League"

    def start(self) -> None:
        self.context.panel.title = self.context.league.id
        self.context.on_league_changed(self._show)

    def _show(self, league: League) -> None:
        self.context.panel.title = league.id


def test_tools_know_the_league_the_user_plays_in(
    config_store: ConfigStore,
    client_log: ClientLog,
    overlay: Overlay,
    tool_data_root: Path,
) -> None:
    manager = ToolManager(
        config_store, client_log, overlay, {"league": LeagueTool}, tool_data_root
    )

    manager.sync(GlobalConfig(league="Standard"))
    (panel,) = overlay.panels
    assert panel.title == "Standard"

    manager.sync(GlobalConfig(league="Hardcore"))
    assert panel.title == "Hardcore"
