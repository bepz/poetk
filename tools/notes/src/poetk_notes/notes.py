"""The notes folder: one Markdown file per note, named after its title."""

from collections.abc import Sequence
from pathlib import Path

SUFFIX = ".md"
NEW_TITLE = "Untitled"

FORBIDDEN_CHARACTERS = '<>:"/\\|?*'
"""Characters Windows doesn't allow in file names."""


class TitleError(ValueError):
    """A title can't be used. The message says why, for the user."""


class NotesFolder:
    """The notes in a folder, oldest first.

    The folder is created when the first note is written.
    """

    def __init__(self, path: Path) -> None:
        """Use the notes in ``path``."""
        self.path = path

    def titles(self) -> list[str]:
        """The titles of the notes, in the order they were created."""
        if not self.path.is_dir():
            return []
        files = [file for file in self.path.glob(f"*{SUFFIX}") if file.is_file()]
        files.sort(key=lambda file: (_created(file), file.stem.lower()))
        return [file.stem for file in files]

    def read(self, title: str) -> str:
        """The Markdown of the note ``title``.

        Raises:
            OSError: If the file can't be read.
        """
        return self.file(title).read_text(encoding="utf-8")

    def write(self, title: str, markdown: str) -> None:
        """Save ``markdown`` as the note ``title``.

        Raises:
            OSError: If the file can't be written.
        """
        self.path.mkdir(parents=True, exist_ok=True)
        self.file(title).write_text(markdown, encoding="utf-8")

    def create(self) -> str:
        """Add an empty note with a title no other note has, and return it.

        Raises:
            OSError: If the file can't be written.
        """
        taken = {title.lower() for title in self.titles()}
        title, number = NEW_TITLE, 1
        while title.lower() in taken:
            number += 1
            title = f"{NEW_TITLE} {number}"
        self.write(title, "")
        return title

    def rename(self, title: str, new_title: str) -> str:
        """Rename the note ``title`` to ``new_title``, and return the new title.

        Surrounding whitespace is removed from ``new_title``.

        Raises:
            TitleError: If ``new_title`` can't be used.
            OSError: If the file can't be renamed.
        """
        new_title = new_title.strip()
        self.check_title(new_title, ignore=title)
        self.file(title).rename(self.file(new_title))
        return new_title

    def delete(self, title: str) -> None:
        """Delete the note ``title``.

        Raises:
            OSError: If the file can't be deleted.
        """
        self.file(title).unlink()

    def check_title(self, title: str, ignore: str | None = None) -> None:
        """Check that ``title`` can name a note.

        Args:
            title: The title to check.
            ignore: A note whose title doesn't count as taken, e.g. the one
                being renamed.

        Raises:
            TitleError: If ``title`` can't be used.
        """
        if not title:
            raise TitleError("The title can't be empty.")
        forbidden = sorted({char for char in title if char in FORBIDDEN_CHARACTERS})
        if forbidden:
            raise TitleError(f"The title can't contain {' '.join(forbidden)}")
        if title.endswith("."):
            raise TitleError("The title can't end with a dot.")
        others = {other.lower() for other in self.titles() if other != ignore}
        if title.lower() in others:
            raise TitleError(f"There is a note called {title} already.")

    def file(self, title: str) -> Path:
        """The file of the note ``title``."""
        return self.path / f"{title}{SUFFIX}"


def _created(file: Path) -> float:
    """When ``file`` was created, or else last changed."""
    status = file.stat()
    # Windows and macOS know when a file was created, Linux doesn't.
    return getattr(status, "st_birthtime", status.st_mtime)


def in_order(titles: Sequence[str], order: Sequence[str]) -> list[str]:
    """``titles`` in the user's ``order``.

    Titles ``order`` doesn't list, e.g. of notes added outside poetk, follow
    in the order of ``titles``. Titles in ``order`` without a note are left out.
    """
    known = [title for title in order if title in titles]
    return known + [title for title in titles if title not in known]


def matches(query: str, title: str, markdown: str) -> bool:
    """Whether the note's title or Markdown contains ``query``, in any case."""
    query = query.casefold()
    return query in title.casefold() or query in markdown.casefold()
