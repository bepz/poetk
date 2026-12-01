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
