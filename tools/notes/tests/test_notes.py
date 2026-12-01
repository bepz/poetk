import re
import time
from pathlib import Path

import pytest
from poetk_notes.notes import NotesFolder, TitleError


@pytest.fixture
def folder(tmp_path: Path) -> NotesFolder:
    return NotesFolder(tmp_path / "notes")


def test_missing_folder_has_no_notes(folder: NotesFolder) -> None:
    assert folder.titles() == []


def test_notes_are_listed_in_creation_order(folder: NotesFolder) -> None:
    for title in ("Zones", "Act 1", "Bosses"):
        folder.write(title, "")
        time.sleep(0.01)  # Files made within a millisecond share their creation time.

    assert folder.titles() == ["Zones", "Act 1", "Bosses"]


def test_only_markdown_files_are_notes(folder: NotesFolder) -> None:
    folder.write("Act 1", "")
    (folder.path / "todo.txt").write_text("")
    (folder.path / "folder.md").mkdir()

    assert folder.titles() == ["Act 1"]


def test_written_note_reads_back(folder: NotesFolder) -> None:
    folder.write("Act 1", "# Act 1\n- Kill the **Devourer**")

    assert folder.read("Act 1") == "# Act 1\n- Kill the **Devourer**"
    assert (folder.path / "Act 1.md").is_file()


def test_new_notes_get_a_free_title(folder: NotesFolder) -> None:
    folder.write("untitled", "")

    assert folder.create() == "Untitled 2"
    assert folder.create() == "Untitled 3"
    assert folder.read("Untitled 2") == ""


def test_rename_renames_the_file(folder: NotesFolder) -> None:
    folder.write("Untitled", "text")

    assert folder.rename("Untitled", "  Act 1 ") == "Act 1"

    assert folder.titles() == ["Act 1"]
    assert folder.read("Act 1") == "text"


def test_rename_can_change_only_the_case(folder: NotesFolder) -> None:
    folder.write("act 1", "")

    folder.rename("act 1", "Act 1")

    assert folder.titles() == ["Act 1"]


@pytest.mark.parametrize(
    ("title", "problem"),
    [
        ("   ", "can't be empty"),
        ("Act 1: Clearfell?", "can't contain : ?"),
        ("Act 1.", "can't end with a dot"),
        ("BOSSES", "There is a note called BOSSES already."),
    ],
)
def test_rename_rejects_unusable_titles(
    folder: NotesFolder, title: str, problem: str
) -> None:
    folder.write("Act 1", "")
    time.sleep(0.01)
    folder.write("Bosses", "")

    with pytest.raises(TitleError, match=re.escape(problem)):
        folder.rename("Act 1", title)

    assert folder.titles() == ["Act 1", "Bosses"]


def test_delete_removes_the_file(folder: NotesFolder) -> None:
    folder.write("Act 1", "")

    folder.delete("Act 1")

    assert folder.titles() == []
