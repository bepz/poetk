from importlib.metadata import Distribution, EntryPoint, entry_points
from os import PathLike
from pathlib import Path
from typing import override

import pytest
from build_windows import (
    BundledTool,
    missing_tools,
    pyinstaller_arguments,
    runtime_distributions,
    third_party_notices,
    tools_to_bundle,
)

NOTES = BundledTool("notes", "poetk-notes", "poetk_notes")
ECONOMY = BundledTool("economy", "poetk-economy", "poetk_economy")


def test_bundles_every_built_in_tool() -> None:
    tools = tools_to_bundle(entry_points(group="poetk.tools"))

    assert [tool.id for tool in tools] == [
        "campaign-guide",
        "craft-assist",
        "economy",
        "notes",
        "runic-remnant",
        "session-stats",
        "speedrun-timer",
        "whispers",
    ]
    assert NOTES in tools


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

    assert missing_tools(log, [NOTES, ECONOMY]) == ["economy"]


class FakeDistribution(Distribution):
    """A distribution whose files are given as texts."""

    def __init__(self, files: dict[str, str]) -> None:
        self._files = files

    @override
    def read_text(self, filename: str) -> str | None:
        return self._files.get(filename)

    @override
    def locate_file(self, path: str | PathLike[str]) -> Path:
        raise NotImplementedError


OWN = ["poetk", "poetk-notes"]


@pytest.fixture(scope="module")
def notices() -> str:
    return third_party_notices(runtime_distributions(OWN), OWN, "PYTHON LICENSE")


def test_runtime_distributions_follow_the_requirements() -> None:
    names = [bundled.metadata["Name"] for bundled in runtime_distributions(OWN)]

    for name in ("poetk", "poetk-notes", "pydantic", "pydantic_core", "shiboken6"):
        assert name in names


@pytest.mark.parametrize(
    "expected",
    [
        "PYTHON LICENSE",
        "pydantic 2.",
        "Velopack Ltd.",
        "License: MIT",
        "GNU LESSER GENERAL PUBLIC LICENSE",
        "GNU GENERAL PUBLIC LICENSE",
        "https://download.qt.io/official_releases/QtForPython/",
        "JetBrains Mono 2.305",
        "The JetBrains Mono Project Authors",
        "SIL OPEN FONT LICENSE Version 1.1",
        "Krakenbul",
        "https://creativecommons.org/licenses/by-nc-sa/3.0/",
    ],
)
def test_notices_name_the_bundled_software_and_licenses(
    notices: str, expected: str
) -> None:
    assert expected in notices


def test_notices_leave_out_poetk_and_qts_commercial_license(notices: str) -> None:
    assert "poetk-notes" not in notices
    assert "commercial Qt licenses" not in notices
    assert notices.count("GNU LESSER GENERAL PUBLIC LICENSE") == 1


def test_a_distribution_without_license_text_stops_the_build() -> None:
    unlicensed = FakeDistribution({"METADATA": "Name: unlicensed\nVersion: 1.0\n"})

    with pytest.raises(SystemExit, match="unlicensed comes without its license"):
        third_party_notices([unlicensed], [], "PYTHON LICENSE")
