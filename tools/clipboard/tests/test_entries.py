import pytest
from poetk_clipboard.entries import LABEL_LENGTH, Entry, ToolHotkey

RESET = ToolHotkey(action="stats.reset_hotkey", title="Reset")


@pytest.mark.parametrize(
    ("entry", "title"),
    [
        (Entry(text="/hideout"), "/hideout"),
        (Entry(text="/kick Friend", label=" Kick "), "Kick"),
        (Entry(text="first line\nsecond line"), "first line"),
        (Entry(text="x" * 40), "x" * (LABEL_LENGTH - 1) + "…"),
        (Entry(), ""),
        (Entry(text="/hideout", hotkey=RESET), "Reset"),
        (Entry(label="New session", hotkey=RESET), "New session"),
    ],
    ids=[
        "text",
        "label",
        "first line",
        "long text",
        "empty",
        "hotkey",
        "labelled hotkey",
    ],
)
def test_title_is_the_label_or_the_texts_start(entry: Entry, title: str) -> None:
    assert entry.title == title
