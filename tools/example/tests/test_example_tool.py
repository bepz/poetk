from collections.abc import Iterator
from pathlib import Path

import pytest
from poetk_example import ExampleConfig, ExampleTool
from pydantic import ValidationError
from PySide6.QtWidgets import QLabel

from poetk.testing import ToolTester


@pytest.fixture
def tester(qapp: object, tmp_path: Path) -> Iterator[ToolTester[ExampleTool]]:
    tester = ToolTester(ExampleTool, tmp_path, tool_id="example")
    tester.start()
    yield tester
    tester.stop()


def panel_texts(tester: ToolTester[ExampleTool]) -> list[str]:
    assert tester.tool is not None
    widgets = tester.tool.context.panel.widgets
    return [widget.text() for widget in widgets if isinstance(widget, QLabel)]


def test_shows_greeting_target_and_unknown_area(
    tester: ToolTester[ExampleTool],
) -> None:
    assert panel_texts(tester) == [
        "Hello, Exile!",
        "Target level: 90",
        "Area: unknown",
    ]


def test_shows_changed_options(tester: ToolTester[ExampleTool]) -> None:
    tester.config.update(ExampleConfig(name="Kitava", target_level=65))

    assert panel_texts(tester)[:2] == ["Hello, Kitava!", "Target level: 65"]


def test_shows_entered_area(tester: ToolTester[ExampleTool]) -> None:
    tester.log("[SCENE] Set Source [Dreadnought Vanguard]")

    assert panel_texts(tester)[2] == "Area: Dreadnought Vanguard"


def test_panel_is_titled_with_tool_name(tester: ToolTester[ExampleTool]) -> None:
    assert tester.tool is not None
    assert tester.tool.context.panel.title == "Hello World"


def test_name_must_not_be_empty() -> None:
    with pytest.raises(ValidationError):
        ExampleConfig(name="")


@pytest.mark.parametrize("level", [0, 101])
def test_target_level_must_be_a_character_level(level: int) -> None:
    with pytest.raises(ValidationError):
        ExampleConfig(target_level=level)


def test_panels_have_their_icons(tester: ToolTester[ExampleTool]) -> None:
    icons = [panel.icon for panel in tester.overlay.panels]

    assert len(icons) == 1
    assert all(icon is not None and icon.is_file() for icon in icons)
