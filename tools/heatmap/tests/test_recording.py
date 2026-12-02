from collections import Counter

import pytest
from poetk_heatmap.recording import CELL_SIZE, Button, Recording


@pytest.fixture
def recording() -> Recording:
    """A grid of 10 by 5 cells."""
    return Recording(columns=10, rows=5)


def test_grid_fits_the_screen() -> None:
    recording = Recording.for_screen(1920, 1081)

    assert (recording.columns, recording.rows) == (1920 // CELL_SIZE, 136)
    assert recording.is_empty


@pytest.mark.parametrize(
    ("point", "cell"),
    [((0.0, 0.0), (0, 0)), ((0.55, 0.5), (5, 2)), ((1.0, 1.0), (9, 4))],
)
def test_points_fall_into_cells(
    recording: Recording, point: tuple[float, float], cell: tuple[int, int]
) -> None:
    assert recording.cell_at(point) == cell


def test_a_move_counts_every_cell_it_passes(recording: Recording) -> None:
    recording.add_move((0.05, 0.1), (0.45, 0.1))

    assert recording.moves == 1
    assert recording.movement == Counter({(1, 0): 1, (2, 0): 1, (3, 0): 1, (4, 0): 1})


def test_a_move_within_a_cell_counts_that_cell(recording: Recording) -> None:
    recording.add_move((0.51, 0.5), (0.55, 0.5))

    assert recording.movement == Counter({(5, 2): 1})


def test_standing_still_counts_nothing(recording: Recording) -> None:
    recording.add_move((0.5, 0.5), (0.5, 0.5))

    assert recording.is_empty


def test_clicks_count_per_button(recording: Recording) -> None:
    recording.add_click(Button.LEFT, (0.5, 0.5))
    recording.add_click(Button.LEFT, (0.5, 0.5))
    recording.add_click(Button.RIGHT, (0.0, 0.0))

    assert recording.clicks[Button.LEFT] == Counter({(5, 2): 2})
    assert recording.click_count(Button.LEFT) == 2
    assert recording.click_count(Button.RIGHT) == 1
    assert not recording.is_empty


def test_saved_recording_loads_the_same(recording: Recording) -> None:
    recording.add_move((0.05, 0.1), (0.45, 0.9))
    recording.add_click(Button.LEFT, (0.5, 0.5))
    recording.add_click(Button.RIGHT, (0.9, 0.9))

    assert Recording.load(recording.save()) == recording
