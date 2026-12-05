"""What a tool keeps between sessions: its state, and files of its own."""

import time
from pathlib import Path

from pydantic import BaseModel, ValidationError

# How often `save_text` tries to replace a file another program has open.
_REPLACE_ATTEMPTS = 10

_REPLACE_RETRY_SECONDS = 0.05


class StateFile[S: BaseModel]:
    """A tool's state of one Pydantic model, kept as JSON in a file.

    Get one from `ToolContext.state_file`. Loading never fails: a missing,
    unreadable or invalid file gives the model's defaults, so a tool simply
    starts fresh.
    """

    def __init__(self, path: Path, model: type[S]) -> None:
        """Keep state of ``model`` in the file at ``path``."""
        self._path = path
        self._model = model

    @property
    def path(self) -> Path:
        """The file that keeps the state."""
        return self._path

    @property
    def model(self) -> type[S]:
        """The Pydantic model of the state."""
        return self._model

    def load(self) -> S:
        """The saved state, or the model's defaults if there is none."""
        try:
            return self._model.model_validate_json(
                self._path.read_text(encoding="utf-8")
            )
        except OSError, ValidationError:
            return self._model()

    def save(self, state: S) -> None:
        """Save ``state``, replacing what was saved before.

        The file is replaced only once the new state is written in full, so
        a crash while saving leaves the state saved before.

        Raises:
            OSError: If the file can't be written. The file stays as it was.
        """
        save_text(self._path, state.model_dump_json(indent=2) + "\n")


def save_text(path: Path, text: str) -> None:
    """Write ``text`` to the file at ``path``, replacing what it held before.

    Like `StateFile.save`, it replaces the file only once ``text`` is
    written in full, so a crash while saving leaves the file as it was. Use
    it for the files a tool keeps, like notes. The folder is created if
    needed.

    Raises:
        OSError: If the file can't be written. The file stays as it was.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    unfinished = path.with_name(path.name + ".tmp")
    unfinished.write_text(text, encoding="utf-8")
    # On Windows, a virus scanner or the search indexer may still read the
    # file, which keeps it from being replaced for a moment.
    for _attempt in range(_REPLACE_ATTEMPTS - 1):
        try:
            unfinished.replace(path)
        except PermissionError:
            time.sleep(_REPLACE_RETRY_SECONDS)
        else:
            return
    unfinished.replace(path)
