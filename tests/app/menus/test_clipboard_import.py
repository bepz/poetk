import json
from pathlib import Path
from typing import Any

import pytest

from poetk.app.menus.clipboard_import import MENU_NAME, import_clipboard
from poetk.app.menus.config import ChatCommand, MenuItem, PasteText, UseHotkey

ENTRIES = [
    {"text": "/hideout", "label": "", "send": True, "hotkey": None},
    {"text": "waystone", "label": "Maps", "send": False, "hotkey": None},
    {
        "text": "",
        "label": "",
        "send": False,
        "hotkey": {"action": "stats.reset", "title": "Reset"},
    },
]


@pytest.fixture
def options_file(tmp_path: Path) -> Path:
    return tmp_path / "config.json"


@pytest.fixture
def tools_dir(tmp_path: Path) -> Path:
    return tmp_path / "tools"


def save(path: Path, content: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content), encoding="utf-8")


def save_entries(tools_dir: Path, entries: list[dict[str, Any]]) -> None:
    save(tools_dir / "clipboard" / "state.json", {"entries": entries})


def test_entries_and_hotkey_become_a_menu(options_file: Path, tools_dir: Path) -> None:
    save_entries(tools_dir, ENTRIES)
    save(options_file, {"tools": {"clipboard": {"menu_hotkey": "F2"}}})

    menu = import_clipboard(options_file, tools_dir)

    assert menu is not None
    assert (menu.name, menu.hotkey) == (MENU_NAME, "F2")
    assert menu.items == [
        MenuItem(action=ChatCommand(text="/hideout")),
        MenuItem(label="Maps", action=PasteText(text="waystone")),
        MenuItem(action=UseHotkey(id="stats.reset", title="Reset")),
    ]


@pytest.mark.parametrize(
    "options",
    [
        {},
        {"tools": {"clipboard": {"menu_hotkey": "not a hotkey"}}},
        {
            "poetk": {"enabled_tools": {"clipboard": False}},
            "tools": {"clipboard": {"menu_hotkey": "F2"}},
        },
    ],
    ids=["not set", "invalid", "switched off"],
)
def test_hotkey_that_didnt_open_the_clipboard_is_left_out(
    options_file: Path, tools_dir: Path, options: dict[str, Any]
) -> None:
    save_entries(tools_dir, ENTRIES)
    save(options_file, options)

    menu = import_clipboard(options_file, tools_dir)

    assert menu is not None
    assert menu.hotkey is None
    assert len(menu.items) == len(ENTRIES)


def test_nothing_to_import_without_entries(options_file: Path, tools_dir: Path) -> None:
    assert import_clipboard(options_file, tools_dir) is None

    save_entries(tools_dir, [])
    assert import_clipboard(options_file, tools_dir) is None
