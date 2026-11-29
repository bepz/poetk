from collections.abc import Callable
from pathlib import Path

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
    config: ConfigSection[ExampleConfig],
    client_log: ClientLog,
    overlay: Overlay,
    tool_data_root: Path,
) -> ExampleTool:
    context = ToolContext(
        ExampleTool.name,
        config,
        client_log,
        overlay,
        data_dir=tool_data_root / "example",
    )
    tool = ExampleTool(context)
    tool.start()
    return tool


def panel_texts(overlay: Overlay) -> list[str]:
    (panel,) = overlay.panels
    labels = [widget for widget in panel.widgets if isinstance(widget, QLabel)]
    return [label.text() for label in labels]


def test_shows_greeting_target_and_unknown_area(
    tool: ExampleTool, overlay: Overlay
) -> None:
    assert panel_texts(overlay) == [
        "Hello, Exile!",
        "Target level: 90",
        "Area: unknown",
    ]


def test_shows_changed_options(
    tool: ExampleTool, overlay: Overlay, config: ConfigSection[ExampleConfig]
) -> None:
    config.update(ExampleConfig(name="Kitava", target_level=65))

    assert panel_texts(overlay)[:2] == ["Hello, Kitava!", "Target level: 65"]


def test_shows_entered_area(
    tool: ExampleTool,
    overlay: Overlay,
    client_log: ClientLog,
    write_log: Callable[[str], None],
) -> None:
    write_log("[SCENE] Set Source [Dreadnought Vanguard]")
    client_log.poll()

    assert panel_texts(overlay)[2] == "Area: Dreadnought Vanguard"


def test_panel_is_titled_with_tool_name(tool: ExampleTool, overlay: Overlay) -> None:
    (panel,) = overlay.panels

    assert panel.title == "Hello World"


def test_name_must_not_be_empty() -> None:
    with pytest.raises(ValidationError):
        ExampleConfig(name="")


@pytest.mark.parametrize("level", [0, 101])
def test_target_level_must_be_a_character_level(level: int) -> None:
    with pytest.raises(ValidationError):
        ExampleConfig(target_level=level)
