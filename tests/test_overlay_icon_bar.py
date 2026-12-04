from collections.abc import Callable

import pytest
from PySide6.QtCore import QEvent, QPoint, QRect, Qt
from PySide6.QtWidgets import QApplication, QFrame, QLabel, QPushButton, QWidget
from pytestqt.qtbot import QtBot

from poetk.overlay import IconBarDirection, Overlay, OverlayMode, OverlayPanel

MARGIN = 16
"""Space between the screen's edges and the icon bar in its corner."""


@pytest.fixture
def interactive(overlay: Overlay, qtbot: QtBot) -> Overlay:
    overlay.show()
    overlay.mode = OverlayMode.INTERACTIVE
    qtbot.waitExposed(overlay.window)
    return overlay


@pytest.fixture
def moves(interactive: Overlay) -> list[None]:
    moves: list[None] = []
    interactive.on_icon_bar_moved(lambda: moves.append(None))
    return moves


def child[W: QWidget](overlay: Overlay, kind: type[W], name: str) -> W:
    widget = overlay.window.findChild(kind, name)
    assert widget is not None
    return widget


def bar(overlay: Overlay) -> QFrame:
    return child(overlay, QFrame, "iconBar")


def bar_menu(overlay: Overlay) -> QFrame:
    return child(overlay, QFrame, "iconBarMenu")


def options_icon(overlay: Overlay) -> QRect:
    """Where the options icon is on the overlay."""
    icon = child(overlay, QPushButton, "optionsButton")
    return QRect(icon.mapTo(overlay.window, QPoint(0, 0)), icon.size())


def grip(overlay: Overlay) -> QPushButton:
    [grip] = [
        button
        for button in bar(overlay).findChildren(QPushButton)
        if button.toolTip() == "Drag to move"
    ]
    return grip


def menu_button(overlay: Overlay, tooltip: str) -> QPushButton:
    [button] = [
        button
        for button in bar_menu(overlay).findChildren(QPushButton)
        if button.toolTip() == tooltip
    ]
    return button


def drag_grip(qtbot: QtBot, overlay: Overlay, offset: QPoint) -> None:
    handle = grip(overlay)
    start = QPoint(5, 5)
    qtbot.mousePress(handle, Qt.MouseButton.LeftButton, pos=start)
    qtbot.mouseMove(handle, start + offset)
    qtbot.mouseRelease(handle, Qt.MouseButton.LeftButton, pos=start + offset)


def hover(widget: QWidget) -> None:
    QApplication.sendEvent(widget, QEvent(QEvent.Type.Enter))


def unhover(widget: QWidget) -> None:
    QApplication.sendEvent(widget, QEvent(QEvent.Type.Leave))


def minimized_panel(overlay: Overlay, title: str = "Notes editor") -> OverlayPanel:
    panel = overlay.add_panel(title)
    overlay.set_minimized(panel, True)
    return panel


def in_the_corner(overlay: Overlay) -> bool:
    """Whether the bar's top right corner is in the overlay's, with margins."""
    frame = bar(overlay).geometry()
    width = overlay.window.width()
    return frame.right() + 1 == width - MARGIN and frame.top() == MARGIN


def test_starts_in_the_top_right_corner(interactive: Overlay) -> None:
    assert in_the_corner(interactive)
    assert interactive.icon_bar_position is None
    assert interactive.icon_bar_direction is IconBarDirection.LEFT


def test_shows_in_interactive_mode_only(interactive: Overlay) -> None:
    interactive.mode = OverlayMode.PASSIVE

    assert bar(interactive).isHidden()


def test_dragging_the_grip_moves_it(
    interactive: Overlay, moves: list[None], qtbot: QtBot
) -> None:
    start = options_icon(interactive).topLeft()

    drag_grip(qtbot, interactive, QPoint(-300, 200))

    moved_to = start + QPoint(-300, 200)
    assert options_icon(interactive).topLeft() == moved_to
    assert interactive.icon_bar_position == (moved_to.x(), moved_to.y())
    assert moves == [None]


def test_stays_on_the_screen(interactive: Overlay, qtbot: QtBot) -> None:
    drag_grip(qtbot, interactive, QPoint(5000, 5000))

    assert interactive.window.rect().contains(bar(interactive).geometry())
    icon = options_icon(interactive)
    assert interactive.icon_bar_position == (icon.x(), icon.y())


@pytest.mark.parametrize(
    ("direction", "before_the_icon"),
    [
        (IconBarDirection.LEFT, lambda icon, grip: grip.left() > icon.right()),
        (IconBarDirection.DOWN, lambda icon, grip: grip.bottom() < icon.top()),
        (IconBarDirection.RIGHT, lambda icon, grip: grip.right() < icon.left()),
        (IconBarDirection.UP, lambda icon, grip: grip.top() > icon.bottom()),
    ],
    ids=["left", "down", "right", "up"],
)
def test_grip_is_before_the_options_icon(
    interactive: Overlay,
    direction: IconBarDirection,
    before_the_icon: Callable[[QRect, QRect], bool],
) -> None:
    interactive.icon_bar_position = (400, 300)
    interactive.icon_bar_direction = direction
    minimized_panel(interactive)

    handle = grip(interactive)
    position = handle.mapTo(interactive.window, QPoint(0, 0))
    assert before_the_icon(options_icon(interactive), QRect(position, handle.size()))


def test_stays_in_the_screens_corner(interactive: Overlay) -> None:
    interactive.icon_bar_direction = IconBarDirection.RIGHT

    interactive.icon_bar_position = (0, 0)

    assert interactive.icon_bar_position == (0, 0)
    assert not in_the_corner(interactive)


def test_other_buttons_dont_move_it(interactive: Overlay, qtbot: QtBot) -> None:
    handle = grip(interactive)

    qtbot.mousePress(handle, Qt.MouseButton.RightButton, pos=QPoint(5, 5))
    qtbot.mouseMove(handle, QPoint(105, 105))
    qtbot.mouseRelease(handle, Qt.MouseButton.RightButton, pos=QPoint(105, 105))

    assert interactive.icon_bar_position is None


def test_restored_position_isnt_reported(
    interactive: Overlay, moves: list[None]
) -> None:
    interactive.icon_bar_position = (100, 200)
    interactive.icon_bar_direction = IconBarDirection.DOWN

    assert options_icon(interactive).topLeft() == QPoint(100, 200)
    assert moves == []


@pytest.mark.parametrize(
    ("direction", "grows_towards"),
    [
        (IconBarDirection.LEFT, lambda icon, button: button.right() < icon.left()),
        (IconBarDirection.DOWN, lambda icon, button: button.top() > icon.bottom()),
        (IconBarDirection.RIGHT, lambda icon, button: button.left() > icon.right()),
        (IconBarDirection.UP, lambda icon, button: button.bottom() < icon.top()),
    ],
    ids=["left", "down", "right", "up"],
)
def test_grows_away_from_the_options_icon(
    interactive: Overlay,
    direction: IconBarDirection,
    grows_towards: Callable[[QRect, QRect], bool],
) -> None:
    interactive.icon_bar_position = (400, 300)
    interactive.icon_bar_direction = direction

    minimized_panel(interactive)

    [button] = interactive.dock_buttons
    position = button.mapTo(interactive.window, QPoint(0, 0))
    icon = options_icon(interactive)
    assert icon.topLeft() == QPoint(400, 300)
    assert grows_towards(icon, QRect(position, button.size()))


def test_options_icon_stays_while_buttons_come_and_go(interactive: Overlay) -> None:
    icon = options_icon(interactive)

    panel = minimized_panel(interactive)
    assert options_icon(interactive) == icon
    interactive.set_minimized(panel, False)

    assert options_icon(interactive) == icon


class TestMenu:
    def test_shows_past_the_grip_while_hovered(
        self, interactive: Overlay, qtbot: QtBot
    ) -> None:
        hover(bar(interactive))

        menu = bar_menu(interactive)
        assert menu.isVisible()
        assert menu.geometry().right() < bar(interactive).geometry().left()
        unhover(bar(interactive))
        qtbot.waitUntil(lambda: not menu.isVisible())

    def test_stays_if_the_menu_is_entered_before_the_bar_is_left(
        self, interactive: Overlay, qtbot: QtBot
    ) -> None:
        hover(bar(interactive))
        menu = bar_menu(interactive)

        hover(menu)
        unhover(bar(interactive))

        qtbot.wait(400)
        assert menu.isVisible()

    def test_stays_while_the_mouse_moves_onto_it(
        self, interactive: Overlay, qtbot: QtBot
    ) -> None:
        hover(bar(interactive))
        menu = bar_menu(interactive)

        unhover(bar(interactive))
        hover(menu)

        qtbot.wait(400)
        assert menu.isVisible()

    @pytest.mark.parametrize(
        ("position", "direction", "beside"),
        [
            ((60, 300), IconBarDirection.LEFT, "below"),
            ((60, 5000), IconBarDirection.LEFT, "above"),
            ((5000, 5000), IconBarDirection.DOWN, "left"),
            ((40, 0), IconBarDirection.UP, "right"),
        ],
    )
    def test_without_room_past_the_grip_goes_beside_the_bar(
        self,
        interactive: Overlay,
        position: tuple[int, int],
        direction: IconBarDirection,
        beside: str,
    ) -> None:
        interactive.icon_bar_direction = direction
        interactive.icon_bar_position = position

        hover(bar(interactive))

        frame = bar(interactive).geometry()
        menu = bar_menu(interactive).geometry()
        if beside == "below":
            assert menu.top() > frame.bottom()
        elif beside == "above":
            assert menu.bottom() < frame.top()
        elif beside == "left":
            assert menu.right() < frame.left()
        else:
            assert menu.left() > frame.right()

    def test_not_while_dragging(self, interactive: Overlay, qtbot: QtBot) -> None:
        handle = grip(interactive)
        qtbot.mousePress(handle, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))

        hover(bar(interactive))

        assert not bar_menu(interactive).isVisible()
        qtbot.mouseRelease(handle, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))

    def test_closes_in_passive_mode(self, interactive: Overlay) -> None:
        hover(bar(interactive))

        interactive.mode = OverlayMode.PASSIVE

        assert not bar_menu(interactive).isVisible()

    def test_follows_the_bar_as_buttons_come(self, interactive: Overlay) -> None:
        hover(bar(interactive))

        minimized_panel(interactive)

        menu = bar_menu(interactive).geometry()
        assert menu.right() < bar(interactive).geometry().left()

    def test_turn_button_turns_the_bar_around_the_options_icon(
        self, interactive: Overlay, moves: list[None]
    ) -> None:
        interactive.icon_bar_position = (400, 300)
        hover(bar(interactive))
        turn = menu_button(interactive, "Turn the bar")

        directions = []
        for _ in range(4):
            turn.click()
            directions.append(interactive.icon_bar_direction)
            assert options_icon(interactive).topLeft() == QPoint(400, 300)

        assert directions == [
            IconBarDirection.DOWN,
            IconBarDirection.RIGHT,
            IconBarDirection.UP,
            IconBarDirection.LEFT,
        ]
        assert moves == [None] * 4

    def test_turning_in_the_corner_keeps_it_there(self, interactive: Overlay) -> None:
        hover(bar(interactive))

        menu_button(interactive, "Turn the bar").click()

        assert interactive.icon_bar_position is None
        assert interactive.icon_bar_direction is IconBarDirection.DOWN
        assert in_the_corner(interactive)

    def test_reset_button_puts_it_back_in_the_corner(
        self, interactive: Overlay, moves: list[None], qtbot: QtBot
    ) -> None:
        corner = options_icon(interactive)
        drag_grip(qtbot, interactive, QPoint(-300, 200))
        interactive.icon_bar_direction = IconBarDirection.UP
        hover(bar(interactive))
        reset = menu_button(interactive, "Back to the top right corner")
        assert reset.isEnabled()

        reset.click()

        assert options_icon(interactive) == corner
        assert interactive.icon_bar_position is None
        assert interactive.icon_bar_direction is IconBarDirection.LEFT
        assert not bar_menu(interactive).isVisible()
        assert moves == [None, None]

    def test_reset_button_is_disabled_in_the_corner(self, interactive: Overlay) -> None:
        hover(bar(interactive))

        assert not menu_button(interactive, "Back to the top right corner").isEnabled()


class TestOptions:
    @pytest.fixture
    def options(self, interactive: Overlay) -> QWidget:
        options = QLabel("options")
        options.setFixedSize(200, 150)
        interactive.show_options(options)
        frame = options.parentWidget()
        assert frame is not None
        return frame

    def test_open_below_the_icon_in_the_corner(
        self, interactive: Overlay, options: QWidget, qtbot: QtBot
    ) -> None:
        qtbot.wait(10)

        assert options.geometry().top() > options_icon(interactive).bottom()
        assert options.geometry().right() == bar(interactive).geometry().right()

    @pytest.mark.parametrize(
        ("position", "direction", "where"),
        [
            ((40, 2000), IconBarDirection.RIGHT, "above, from its left"),
            ((5000, 300), IconBarDirection.DOWN, "left of it, from its top"),
            ((40, 2000), IconBarDirection.UP, "right of it, up from its bottom"),
        ],
    )
    def test_open_next_to_the_moved_icon(
        self,
        interactive: Overlay,
        options: QWidget,
        position: tuple[int, int],
        direction: IconBarDirection,
        where: str,
    ) -> None:
        interactive.icon_bar_direction = direction
        interactive.icon_bar_position = position

        icon = options_icon(interactive)
        frame = options.geometry()
        if where == "above, from its left":
            assert frame.bottom() < icon.top()
            assert frame.left() == icon.left()
        elif where == "left of it, from its top":
            assert frame.right() < icon.left()
            assert frame.top() == icon.top()
        else:
            assert frame.left() > icon.right()
            assert frame.bottom() == icon.bottom()

    def test_follow_the_dragged_icon(
        self, interactive: Overlay, options: QWidget, qtbot: QtBot
    ) -> None:
        drag_grip(qtbot, interactive, QPoint(-300, 200))

        icon = options_icon(interactive)
        assert options.geometry().top() > icon.bottom()
        assert options.geometry().right() == icon.right()

    def test_opened_after_moving_the_icon_open_next_to_it(
        self, interactive: Overlay, qtbot: QtBot
    ) -> None:
        interactive.icon_bar_position = (40, 300)
        options = QLabel("options")

        interactive.show_options(options)

        frame = options.parentWidget()
        assert frame is not None
        assert frame.geometry().top() > options_icon(interactive).bottom()
        assert frame.geometry().left() == options_icon(interactive).left()

    def test_moved_by_the_user_stay_where_they_are(
        self, interactive: Overlay, options: QWidget
    ) -> None:
        interactive.restore_panel_positions({"options": (50, 60)})

        interactive.icon_bar_position = (400, 300)

        assert options.pos() == QPoint(50, 60)

    def test_return_to_their_place_with_the_icon(
        self, interactive: Overlay, options: QWidget, qtbot: QtBot
    ) -> None:
        qtbot.wait(10)
        default = options.geometry()
        interactive.icon_bar_position = (40, 300)

        interactive.icon_bar_position = None
        qtbot.wait(10)

        assert options.geometry() == default


def test_reset_panel_positions_resets_it(
    interactive: Overlay, moves: list[None], qtbot: QtBot
) -> None:
    drag_grip(qtbot, interactive, QPoint(-300, 200))

    interactive.reset_panel_positions()

    assert interactive.icon_bar_position is None
    assert moves == [None, None]


def test_panels_dont_cover_it_after_a_drag(interactive: Overlay, qtbot: QtBot) -> None:
    panel = interactive.add_panel("Area")
    title = panel.frame.findChild(QLabel, "title")
    assert title is not None

    qtbot.mousePress(title, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))
    qtbot.mouseRelease(title, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))

    siblings = interactive.window.children()
    assert siblings.index(bar(interactive)) > siblings.index(panel.frame)
