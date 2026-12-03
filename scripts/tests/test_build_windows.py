from importlib.metadata import EntryPoint, entry_points
from pathlib import Path

import pytest
from build_windows import (
    BundledTool,
    missing_tools,
    pyinstaller_arguments,
    tools_to_bundle,
)

NOTES = BundledTool("notes", "poetk-notes", "poetk_notes")
CLIPBOARD = BundledTool("clipboard", "poetk-clipboard", "poetk_clipboard")


def test_bundles_the_built_in_tools_but_the_example() -> None:
    tools = tools_to_bundle(entry_points(group="poetk.tools"))

    assert NOTES in tools
    assert "example" not in [tool.id for tool in tools]
    assert [tool.id for tool in tools] == sorted(tool.id for tool in tools)


def test_a_tool_without_distribution_stops_the_build() -> None:
    loose = EntryPoint("loose", "loose_tool:Tool", "poetk.tools")

    with pytest.raises(SystemExit, match="loose has no distribution"):
        tools_to_bundle([loose])


def test_pyinstaller_gets_each_tools_code_data_and_metadata() -> None:
    arguments = pyinstaller_arguments([NOTES], Path("poetk.ico"), Path("main.py"))

    assert arguments[0] == "main.py"
    assert "--windowed" in arguments
    for argument in (
        "--collect-submodules=poetk_notes",
        "--collect-data=poetk_notes",
        "--copy-metadata=poetk-notes",
        "--copy-metadata=poetk",
    ):
        assert argument in arguments


def test_missing_tools_are_those_the_log_doesnt_name() -> None:
    log = "2026-12-03 INFO poetk.app.tool_manager: Tool 'notes' started.\n"

    assert missing_tools(log, [NOTES, CLIPBOARD]) == ["clipboard"]
