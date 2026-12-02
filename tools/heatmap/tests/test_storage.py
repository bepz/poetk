import json
from pathlib import Path

import pytest
from poetk_heatmap.recording import Button, Recording
from poetk_heatmap.storage import (
    MAGIC,
    UNREADABLE_SUFFIX,
    RecordingFile,
    decode,
    encode,
)


@pytest.fixture
def recording() -> Recording:
    recording = Recording.for_screen(1920, 1080)
    recording.add_move((0.05, 0.1), (0.45, 0.9))
    recording.add_click(Button.LEFT, (0.5, 0.5))
    recording.add_click(Button.RIGHT, (0.999, 0.999))
    return recording


@pytest.fixture
def file(tmp_path: Path) -> RecordingFile:
    return RecordingFile(tmp_path / "heatmap" / "recording.bin")


def test_saved_recording_loads_the_same(
    file: RecordingFile, recording: Recording
) -> None:
    file.save(recording)

    assert file.load() == recording
    assert file.path.read_bytes().startswith(MAGIC)
    assert [path.name for path in file.path.parent.iterdir()] == ["recording.bin"]


def test_empty_grid_cells_take_almost_no_space(recording: Recording) -> None:
    cells = recording.columns * recording.rows

    assert len(encode(recording)) < cells // 10


def test_without_a_file_there_is_no_recording(file: RecordingFile) -> None:
    assert file.load() is None


@pytest.mark.parametrize(
    "data",
    [b"", b"something else entirely", MAGIC + b"\x02\x00" + bytes(14)],
    ids=["empty", "other file", "other version"],
)
def test_data_of_another_kind_is_refused(data: bytes) -> None:
    with pytest.raises(ValueError, match="Not a heatmap recording"):
        decode(data)


def test_damaged_grids_are_refused(recording: Recording) -> None:
    data = encode(recording)

    with pytest.raises(ValueError, match="damaged"):
        decode(data[:16] + b"not compressed")


def test_incomplete_grids_are_refused(recording: Recording) -> None:
    other = Recording(columns=recording.columns + 1, rows=recording.rows)
    data = encode(recording)
    header_of_other = encode(other)[:16]

    with pytest.raises(ValueError, match="incomplete"):
        decode(header_of_other + data[16:])


def test_unreadable_file_is_kept_aside(file: RecordingFile) -> None:
    file.path.parent.mkdir()
    file.path.write_bytes(b"broken")

    assert file.load() is None
    assert not file.path.exists()
    kept = file.path.with_name(file.path.name + UNREADABLE_SUFFIX)
    assert kept.read_bytes() == b"broken"


def test_a_file_that_cant_be_opened_gives_no_recording(file: RecordingFile) -> None:
    file.path.mkdir(parents=True)  # A folder instead of a file.

    assert file.load() is None


def test_failed_save_keeps_what_was_saved_before(
    file: RecordingFile, recording: Recording
) -> None:
    file.save(recording)
    file.path.with_name(file.path.name + ".tmp").mkdir()  # Can't be written.

    with pytest.raises(OSError):
        file.save(Recording.for_screen(800, 600))

    assert file.load() == recording


def test_json_of_the_first_version_is_converted(file: RecordingFile) -> None:
    old = file.path.with_suffix(".json")
    old.parent.mkdir()
    old.write_text(
        json.dumps(
            {
                "columns": 10,
                "rows": 5,
                "moves": 2,
                "movement": [[1, 0, 2], [2, 0, 1]],
                "left_clicks": [[5, 2, 1]],
                "right_clicks": [],
            }
        ),
        encoding="utf-8",
    )

    recording = file.load()

    assert recording is not None
    assert (recording.columns, recording.rows, recording.moves) == (10, 5, 2)
    assert recording.movement == {(1, 0): 2, (2, 0): 1}
    assert recording.clicks[Button.LEFT] == {(5, 2): 1}
    assert not old.exists()
    assert file.load() == recording


def test_broken_json_of_the_first_version_is_left_alone(file: RecordingFile) -> None:
    old = file.path.with_suffix(".json")
    old.parent.mkdir()
    old.write_text("not JSON", encoding="utf-8")

    assert file.load() is None
    assert old.exists()
