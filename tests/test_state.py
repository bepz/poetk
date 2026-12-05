from pathlib import Path

import pytest
from pydantic import BaseModel, Field

from poetk.state import StateFile, save_text


class Progress(BaseModel):
    step: int = Field(default=0, ge=0)
    zones: list[str] = Field(default_factory=list)


def test_saved_state_loads_unchanged(tmp_path: Path) -> None:
    state = StateFile(tmp_path / "data" / "progress.json", Progress)

    state.save(Progress(step=4, zones=["G1_1", "G1_2"]))

    assert state.load() == Progress(step=4, zones=["G1_1", "G1_2"])


def test_tells_its_file_and_model(tmp_path: Path) -> None:
    state = StateFile(tmp_path / "progress.json", Progress)

    assert state.path == tmp_path / "progress.json"
    assert state.model is Progress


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


def test_save_text_creates_the_folder(tmp_path: Path) -> None:
    path = tmp_path / "notes" / "Atlas.md"

    save_text(path, "# Atlas")

    assert path.read_text(encoding="utf-8") == "# Atlas"
    assert [file.name for file in path.parent.iterdir()] == ["Atlas.md"]


def test_failed_save_text_keeps_the_file_as_it_was(tmp_path: Path) -> None:
    path = tmp_path / "Atlas.md"
    save_text(path, "# Atlas")
    (tmp_path / "Atlas.md.tmp").mkdir()  # Can't be written.

    with pytest.raises(OSError):
        save_text(path, "")

    assert path.read_text(encoding="utf-8") == "# Atlas"


def fail_to_replace(monkeypatch: pytest.MonkeyPatch, times: int) -> None:
    """Make replacing a file fail ``times``, like while a virus scanner reads it."""
    replace = Path.replace
    failures = iter(range(times))

    def replace_unless_in_use(source: Path, target: Path) -> Path:
        if next(failures, None) is not None:
            raise PermissionError("in use")
        return replace(source, target)

    monkeypatch.setattr(Path, "replace", replace_unless_in_use)


def test_save_text_waits_for_the_file_to_be_free(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "Atlas.md"
    fail_to_replace(monkeypatch, times=3)

    save_text(path, "# Atlas")

    assert path.read_text(encoding="utf-8") == "# Atlas"


def test_save_text_gives_up_if_the_file_stays_in_use(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "Atlas.md"
    save_text(path, "# Atlas")
    fail_to_replace(monkeypatch, times=100)

    with pytest.raises(PermissionError):
        save_text(path, "")

    assert path.read_text(encoding="utf-8") == "# Atlas"
