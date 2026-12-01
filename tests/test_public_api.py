"""Built-in tools use only the public API, like tools of others would."""

import re
from pathlib import Path

import pytest

import poetk

TOOLS = Path(__file__).parents[1] / "tools"
POETK_IMPORT = re.compile(r"^\s*(?:from|import) (poetk(?:\.\w+)*)\b", re.MULTILINE)


def poetk_modules(folder: str) -> set[tuple[str, str]]:
    """The poetk modules that files in the tools' ``folder`` import, by file."""
    return {
        (file.relative_to(TOOLS).as_posix(), module)
        for file in TOOLS.glob(f"*/{folder}/**/*.py")
        for module in POETK_IMPORT.findall(file.read_text(encoding="utf-8"))
    }


def test_tools_import_only_from_poetk() -> None:
    internal = {
        (file, module) for file, module in poetk_modules("src") if module != "poetk"
    }

    assert internal == set()


def test_tool_tests_also_use_poetk_testing() -> None:
    allowed = {"poetk", "poetk.testing"}
    internal = {
        (file, module)
        for file, module in poetk_modules("tests")
        if module not in allowed
    }

    assert internal == set()


@pytest.mark.parametrize("name", poetk.__all__)
def test_everything_exported_exists(name: str) -> None:
    assert hasattr(poetk, name)
