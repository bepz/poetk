import pytest
from pydantic import BaseModel, ValidationError

from poetk.hotkeys import (
    MOD_ALT,
    MOD_CONTROL,
    MOD_SHIFT,
    MOD_WIN,
    Hotkey,
    HotkeyError,
    Shortcut,
    parse_shortcut,
)


@pytest.mark.parametrize(
    ("text", "shortcut"),
    [
        ("Ctrl+Shift+Space", Shortcut(MOD_CONTROL | MOD_SHIFT, 0x20)),
        ("Alt+A", Shortcut(MOD_ALT, ord("A"))),
        ("Meta+5", Shortcut(MOD_WIN, ord("5"))),
        ("F1", Shortcut(0, 0x70)),
        ("Ctrl+F12", Shortcut(MOD_CONTROL, 0x7B)),
    ],
)
def test_parse_shortcut(text: str, shortcut: Shortcut) -> None:
    assert parse_shortcut(text) == shortcut


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("", "Invalid shortcut"),
        ("Ctrl+A, B", "Invalid shortcut"),
        ("Ctrl+Home", "use a letter, digit, Space or F1 to F24"),
    ],
)
def test_parse_shortcut_rejects(text: str, problem: str) -> None:
    with pytest.raises(HotkeyError, match=problem):
        parse_shortcut(text)


class Options(BaseModel):
    hotkey: Hotkey | None = None


def test_hotkey_options_are_checked() -> None:
    assert Options(hotkey="Ctrl+F1").hotkey == "Ctrl+F1"
    assert Options().hotkey is None

    with pytest.raises(ValidationError, match="Invalid shortcut"):
        Options(hotkey="Ctrl+Home")


@pytest.mark.parametrize(
    ("text", "blocks"),
    [("K", True), ("Space", True), ("5", True), ("Ctrl+K", False), ("F8", False)],
)
def test_plain_keys_block_typing(text: str, blocks: bool) -> None:
    assert parse_shortcut(text).blocks_typing is blocks
