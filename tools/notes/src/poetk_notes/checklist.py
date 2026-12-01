"""Task items in Markdown: ``- [ ] open`` and ``- [x] done``.

The rendered note shows task items as checkboxes. To tick one, the tool
toggles the task item with the same position in the Markdown, so finding
them here has to agree with the renderer: list items only, and nothing in
code blocks.
"""

import re

_TASK_ITEM = re.compile(r"^(?P<indent> *)(?:[-*+]|\d+[.)]) +\[(?P<mark>[ xX])\](?= |$)")
_FENCE = re.compile(r"^ {0,3}(```|~~~)")
_LIST_ITEM = re.compile(r"^ *(?:[-*+]|\d+[.)])( |$)")

CODE_INDENT = 4
"""Lines indented this far are code, unless they continue a list."""


def task_lines(markdown: str) -> list[int]:
    """The numbers of the lines of ``markdown`` that are task items, in order."""
    lines: list[int] = []
    fence: str | None = None
    in_list = False
    for number, line in enumerate(markdown.split("\n")):
        if fence is not None:
            if line.lstrip().startswith(fence):
                fence = None
            continue
        if match := _FENCE.match(line):
            fence = match[1]
            in_list = False
            continue
        task = _TASK_ITEM.match(line)
        if task and (len(task["indent"]) < CODE_INDENT or in_list):
            lines.append(number)
        if line.strip():
            in_list = bool(_LIST_ITEM.match(line)) or (in_list and line[0] == " ")
    return lines


def toggle_task(markdown: str, index: int) -> str:
    """``markdown`` with its task item number ``index`` ticked or unticked.

    Raises:
        IndexError: If ``markdown`` has no task item ``index``.
    """
    number = task_lines(markdown)[index]
    lines = markdown.split("\n")
    task = _TASK_ITEM.match(lines[number])
    assert task is not None  # task_lines only finds task items.
    mark = " " if task["mark"] != " " else "x"
    position = task.start("mark")
    line = lines[number]
    lines[number] = line[:position] + mark + line[position + 1 :]
    return "\n".join(lines)
