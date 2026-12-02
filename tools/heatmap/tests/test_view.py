from collections.abc import Set

import pytest
from poetk_heatmap.recording import Button, Recording
from poetk_heatmap.view import (
    DOT_COLORS,
    DOT_MAX_RADIUS,
    DOT_MIN_RADIUS,
    GRADIENT,
    MAX_ALPHA,
    HeatmapView,
    Part,
    dot_radius,
    heat_color,
    heat_image,
)
from PySide6.QtGui import QColor, QImage
from pytestqt.qtbot import QtBot


def test_heat_runs_from_faint_blue_to_strong_red() -> None:
    coldest, cool, hottest = heat_color(0.0), heat_color(0.1), heat_color(1.0)

    assert coldest.rgb() == GRADIENT[0][1].rgb()
    assert coldest.alpha() == 0
    assert 0 < cool.alpha() < MAX_ALPHA / 2
    assert hottest.rgb() == GRADIENT[-1][1].rgb()
    assert hottest.alpha() == MAX_ALPHA


def test_heat_blends_between_its_colors() -> None:
    between = heat_color(0.175)  # Halfway from blue to cyan.

    assert between.blue() == 255
    assert 80 < between.green() < 210


def test_heat_image_has_a_pixel_per_cell_and_spreads_the_heat() -> None:
    recording = Recording(columns=4, rows=3)
    recording.add_move((0.1, 0.1), (0.0, 0.0))  # Only the corner cell counts.

    image = heat_image(recording)

    assert (image.width(), image.height()) == (4, 3)
    assert image.pixelColor(0, 0).alpha() == MAX_ALPHA
    assert image.pixelColor(1, 1).alpha() > 0
    assert image.pixelColor(3, 2).alpha() == 0


def test_empty_recording_has_no_heat() -> None:
    image = heat_image(Recording(columns=4, rows=3))

    assert image.pixelColor(0, 0).alpha() == 0


@pytest.mark.parametrize(
    ("clicks", "radius"), [(1, DOT_MIN_RADIUS), (1000, DOT_MAX_RADIUS)]
)
def test_dots_grow_with_the_clicks(clicks: int, radius: float) -> None:
    assert dot_radius(clicks) == radius


def rendered(recording: Recording, parts: Set[Part], qtbot: QtBot) -> QImage:
    view = HeatmapView()
    qtbot.addWidget(view)
    view.resize(100, 50)
    view.show_recording(recording, parts)
    return view.grab().toImage()


@pytest.fixture
def recording() -> Recording:
    """Movement top left, a left click in the middle, a right one bottom right."""
    recording = Recording(columns=10, rows=5)
    recording.add_move((0.0, 0.0), (0.05, 0.05))
    recording.add_click(Button.LEFT, (0.55, 0.5))
    recording.add_click(Button.RIGHT, (0.95, 0.9))
    return recording


def is_like(color: QColor, expected: QColor) -> bool:
    """Whether ``color`` is about ``expected``, e.g. despite antialiasing."""
    return (
        abs(color.red() - expected.red()) < 40
        and abs(color.green() - expected.green()) < 40
        and abs(color.blue() - expected.blue()) < 40
    )


def test_view_draws_the_chosen_parts(recording: Recording, qtbot: QtBot) -> None:
    image = rendered(recording, set(Part), qtbot)

    assert is_like(image.pixelColor(55, 25), DOT_COLORS[Button.LEFT])
    assert is_like(image.pixelColor(95, 45), DOT_COLORS[Button.RIGHT])
    assert image.pixelColor(5, 5) != image.pixelColor(30, 40)


def test_view_leaves_out_hidden_parts(recording: Recording, qtbot: QtBot) -> None:
    image = rendered(recording, {Part.MOVEMENT}, qtbot)

    assert image.pixelColor(55, 25) == image.pixelColor(30, 40)
    assert image.pixelColor(95, 45) == image.pixelColor(30, 40)


def test_view_without_recording_draws_nothing(qtbot: QtBot) -> None:
    view = HeatmapView()
    qtbot.addWidget(view)
    view.resize(20, 20)

    image = view.grab().toImage()

    assert view.parts == set(Part)
    assert image.pixelColor(10, 10) == image.pixelColor(0, 0)


def test_view_can_leave_out_the_movement(recording: Recording, qtbot: QtBot) -> None:
    image = rendered(recording, {Part.LEFT_CLICKS}, qtbot)

    assert image.pixelColor(5, 5) == image.pixelColor(30, 40)
    assert is_like(image.pixelColor(55, 25), DOT_COLORS[Button.LEFT])
