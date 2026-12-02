from pathlib import Path

import pytest
from pydantic import BaseModel, Field

from poetk.state import StateFile


class Progress(BaseModel):
    step: int = Field(default=0, ge=0)
    zones: list[str] = Field(default_factory=list)


def test_saved_state_loads_unchanged(tmp_path: Path) -> None:
    state = StateFile(tmp_path / "data" / "progress.json", Progress)

    state.save(Progress(step=4, zones=["G1_1", "G1_2"]))

    assert state.load() == Progress(step=4, zones=["G1_1", "G1_2"])


@pytest.mark.parametrize("content", [None, "not JSON", '{"step": -1}'])
def test_missing_or_broken_state_starts_fresh(
    tmp_path: Path, content: str | None
) -> None:
    path = tmp_path / "progress.json"
    if content is not None:
        path.write_text(content, encoding="utf-8")

    assert StateFile(path, Progress).load() == Progress()


def test_saving_leaves_no_unfinished_file(tmp_path: Path) -> None:
    state = StateFile(tmp_path / "progress.json", Progress)

    state.save(Progress(step=1))
    state.save(Progress(step=2))

    assert [path.name for path in tmp_path.iterdir()] == ["progress.json"]
    assert state.load() == Progress(step=2)


def test_failed_save_keeps_what_was_saved_before(tmp_path: Path) -> None:
    state = StateFile(tmp_path / "progress.json", Progress)
    state.save(Progress(step=1))
    (tmp_path / "progress.json.tmp").mkdir()  # Can't be written.

    with pytest.raises(OSError):
        state.save(Progress(step=2))

    assert state.load() == Progress(step=1)
