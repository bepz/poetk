import pytest
from poetk_notes.checklist import task_lines, toggle_task
from PySide6.QtGui import QTextBlockFormat, QTextDocument

NOTE = """# Todo
- [ ] one
- [x] two
  - [X] nested
* [ ] star
1. [ ] numbered
- not a task
- [] broken

```
- [ ] in code
```

    - [ ] indented code
text - [ ] inline
~~~
- [ ] in tilde code
~~~
"""


def rendered_tasks(markdown: str) -> list[str]:
    """The text of the task items Qt renders as checkboxes, in order."""
    document = QTextDocument()
    document.setMarkdown(markdown)
    tasks = []
    block = document.begin()
    while block.isValid():
        if block.blockFormat().marker() != QTextBlockFormat.MarkerType.NoMarker:
            tasks.append(block.text())
        block = block.next()
    return tasks


def test_finds_the_task_items_qt_renders(qapp: object) -> None:
    lines = NOTE.split("\n")

    found = [lines[number] for number in task_lines(NOTE)]

    assert [line.split("] ")[1] for line in found] == rendered_tasks(NOTE)


def test_finds_task_items_in_a_list_after_code() -> None:
    markdown = "```\ncode\n```\n- item\n\n    - [ ] continued"

    assert task_lines(markdown) == [5]


@pytest.mark.parametrize(
    ("index", "line", "toggled"),
    [(0, 1, "- [x] one"), (1, 2, "- [ ] two"), (2, 3, "  - [ ] nested")],
)
def test_toggle_ticks_and_unticks(index: int, line: int, toggled: str) -> None:
    result = toggle_task(NOTE, index)

    assert result.split("\n")[line] == toggled


def test_toggling_twice_gives_the_note_back() -> None:
    assert toggle_task(toggle_task(NOTE, 0), 0) == NOTE


def test_toggle_changes_only_that_item() -> None:
    result = toggle_task(NOTE, 3)

    changed = [
        (before, after)
        for before, after in zip(NOTE.split("\n"), result.split("\n"), strict=True)
        if before != after
    ]
    assert changed == [("* [ ] star", "* [x] star")]


def test_toggle_of_a_missing_item_fails() -> None:
    with pytest.raises(IndexError):
        toggle_task("- [ ] only", 1)
