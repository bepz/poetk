import json
from typing import Any

import pytest
from pydantic import BaseModel

from poetk import NoConfig, Tool
from poetk.app.tool_manager import ToolManager
from poetk.client_log import ClientLog
from poetk.config import ConfigStore, GlobalConfig
from poetk.overlay import Overlay

ALL_ENABLED = GlobalConfig()


@pytest.fixture
def manager(
    config_store: ConfigStore,
    client_log: ClientLog,
    overlay: Overlay,
    sample_tools: dict[str, type[Tool[Any]]],
) -> ToolManager:
    return ToolManager(config_store, client_log, overlay, sample_tools)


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
) -> None:
    manager = ToolManager(config_store, client_log, overlay, {"broken": broken_tool})

    manager.sync(ALL_ENABLED)

    assert manager.running == set()
    assert overlay.panels == []
    assert "Tool 'broken' failed to start." in caplog.text


class ToolWithoutOptions(Tool):
    name = "Without options"

    def start(self) -> None:
        self.context.panel.add_label("running")


def test_tool_without_options_runs(
    config_store: ConfigStore, client_log: ClientLog, overlay: Overlay
) -> None:
    manager = ToolManager(
        config_store, client_log, overlay, {"plain": ToolWithoutOptions}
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
) -> None:
    manager = ToolManager(config_store, client_log, overlay, {"stop": FailingStopTool})
    manager.sync(ALL_ENABLED)

    manager.stop_all()

    assert manager.running == set()
    assert overlay.panels == []
    assert "Tool 'stop' failed to stop cleanly." in caplog.text
