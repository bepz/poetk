from collections.abc import Callable

import pytest
from poetk_example import ExampleConfig, ExampleTool
from pydantic import ValidationError
from PySide6.QtWidgets import QLabel

from poetk.client_log import ClientLog
from poetk.config import ConfigSection, ConfigStore
from poetk.overlay import Overlay
from poetk.tool import ToolContext


@pytest.fixture
def config(config_store: ConfigStore) -> ConfigSection[ExampleConfig]:
    section = config_store.register("tools.example", ExampleConfig)
    config_store.load()
    return section


@pytest.fixture
def tool(
    config: ConfigSection[ExampleConfig], client_log: ClientLog, overlay: Overlay
) -> ExampleTool:
    tool = ExampleTool(ToolContext(ExampleTool.name, config, client_log, overlay))
    tool.start()
    return tool


def panel_texts(overlay: Overlay) -> list[str]:
    (panel,) = overlay.panels
    labels = [widget for widget in panel.widgets if isinstance(widget, QLabel)]
    return [label.text() for label in labels]


def test_shows_greeting_and_unknown_area(tool: ExampleTool, overlay: Overlay) -> None:
    assert panel_texts(overlay) == ["Hello, Exile!", "Area: unknown"]


def test_greets_configured_name(
    tool: ExampleTool, overlay: Overlay, config: ConfigSection[ExampleConfig]
) -> None:
    config.update(ExampleConfig(name="Kitava"))

    assert panel_texts(overlay)[0] == "Hello, Kitava!"


def test_shows_entered_area(
    tool: ExampleTool,
    overlay: Overlay,
    client_log: ClientLog,
    write_log: Callable[[str], None],
) -> None:
    write_log("[SCENE] Set Source [Dreadnought Vanguard]")
    client_log.poll()

    assert panel_texts(overlay)[1] == "Area: Dreadnought Vanguard"


def test_panel_is_titled_with_tool_name(tool: ExampleTool, overlay: Overlay) -> None:
    (panel,) = overlay.panels

    assert panel.title == "Hello World"


def test_name_must_not_be_empty() -> None:
    with pytest.raises(ValidationError):
        ExampleConfig(name="")
