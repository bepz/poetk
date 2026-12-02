"""State that a tool keeps between sessions, as a Pydantic model in a file."""

from pathlib import Path

from pydantic import BaseModel, ValidationError


class StateFile[S: BaseModel]:
    """A tool's state of one Pydantic model, kept as JSON in a file.

    Get one from `ToolContext.state_file`. Loading never fails: a missing,
    unreadable or invalid file gives the model's defaults, so a tool simply
    starts fresh.
    """

    def __init__(self, path: Path, model: type[S]) -> None:
        """Keep state of ``model`` in the file at ``path``."""
        self.path = path
        self.model = model

    def load(self) -> S:
        """The saved state, or the model's defaults if there is none."""
        try:
            return self.model.model_validate_json(self.path.read_text(encoding="utf-8"))
        except OSError, ValidationError:
            return self.model()

    def save(self, state: S) -> None:
        """Save ``state``, replacing what was saved before.

        The file is replaced only once the new state is written in full, so
        a crash while saving leaves the state saved before.

        Raises:
            OSError: If the file can't be written. The file stays as it was.
        """
        self.path.parent.mkdir(parents=True, exist_ok=True)
        unfinished = self.path.with_name(self.path.name + ".tmp")
        unfinished.write_text(state.model_dump_json(indent=2) + "\n", encoding="utf-8")
        unfinished.replace(self.path)
