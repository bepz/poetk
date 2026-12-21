from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QCursor, QGuiApplication, QMouseEvent
from PySide6.QtWidgets import QApplication
from pytestqt.qtbot import QtBot

from poetk.radial_menu import (
    CENTER,
    INNER_RADIUS,
    OUTER_RADIUS,
    RadialItem,
    RadialMenu,
    item_at,
    item_center,
)

ICONS = Path(__file__).parents[1] / "src" / "poetk" / "icons"

WAYPOINT = RadialItem(
    "Waypoint", items=[RadialItem("Act 1", value=1), RadialItem("Act 2", value=2)]
)
ITEMS = [
    RadialItem("Town", icon=ICONS / "gear.svg", value="town"),
    RadialItem("Hideout", value="hideout"),
    WAYPOINT,
    RadialItem("Trade", enabled=False, icon=ICONS / "eye.svg"),
]

MIDDLE = (INNER_RADIUS + OUTER_RADIUS) / 2


class TestItemAt:
    @pytest.mark.parametrize(
        ("x", "y", "item"),
        [
            (0, 0, CENTER),
            (0, -MIDDLE, 0),
            (MIDDLE, 0, 1),
            (0, MIDDLE, 2),
            (-MIDDLE, 0, 3),
            (-10, -MIDDLE, 0),
            (0, -OUTER_RADIUS - 1, None),
        ],
        ids=["center", "top", "right", "bottom", "left", "left of top", "outside"],
    )
    def test_items_go_clockwise_from_the_top(
        self, x: float, y: float, item: int | None
    ) -> None:
        assert item_at(x, y, 4) == item

    def test_no_items_no_ring(self) -> None:
        assert item_at(0, -MIDDLE, 0) is None

    @pytest.mark.parametrize("index", range(5))
    def test_each_item_shows_in_its_slice(self, index: int) -> None:
        x, y = item_center(index, 5)

        assert item_at(x, y, 5) == index


class Recorder:
    def __init__(self) -> None:
        self.events: list[object] = []

    def chosen(self, item: RadialItem) -> None:
        self.events.append(item.value)

    def closed(self) -> None:
        self.events.append("closed")


@pytest.fixture
def recorder() -> Recorder:
    return Recorder()


@pytest.fixture
def menu(qtbot: QtBot, recorder: Recorder) -> Iterator[RadialMenu]:
    menu = RadialMenu(ITEMS, recorder.chosen, recorder.closed)
    yield menu
    menu._delete()


def screen_center() -> tuple[int, int]:
    center = QGuiApplication.primaryScreen().geometry().center()
    return (center.x(), center.y())


def click_item(menu: RadialMenu, qtbot: QtBot, index: int | None) -> None:
    """Click item ``index`` of the ring, its center if `CENTER`, or outside."""
    window = menu._window
    if index is None:
        position = QPoint(2, 2)
    elif index == CENTER:
        position = window.rect().center()
    else:
        x, y = item_center(index, len(window.shown))
        position = window.rect().center() + QPoint(round(x), round(y))
    qtbot.mouseClick(window, Qt.MouseButton.LeftButton, pos=position)


class TestMenu:
    def test_opens_around_the_point(self, menu: RadialMenu) -> None:
        at = screen_center()

        menu.open(at)

        assert menu.is_open
        assert menu._window.geometry().center() == QPoint(*at)

    def test_opens_around_the_mouse(self, menu: RadialMenu) -> None:
        menu.open()

        assert menu.is_open

    def test_stays_on_the_screen(self, menu: RadialMenu) -> None:
        screen = QGuiApplication.primaryScreen().geometry()

        menu.open((screen.left(), screen.top()))

        assert screen.contains(menu._window.geometry())

    def test_choosing_an_item_closes_then_reports_it(
        self, menu: RadialMenu, recorder: Recorder, qtbot: QtBot
    ) -> None:
        menu.open(screen_center())

        click_item(menu, qtbot, 1)

        assert not menu.is_open
        assert recorder.events == ["closed", "hideout"]

    def test_choosing_an_item_moves_the_mouse_back(self, qtbot: QtBot) -> None:
        before = QPoint(*screen_center())
        mouse_when_chosen: list[QPoint] = []
        menu = RadialMenu(ITEMS, lambda item: mouse_when_chosen.append(QCursor.pos()))
        QCursor.setPos(before)
        menu.open()
        QCursor.setPos(before + QPoint(0, -round(MIDDLE)))

        click_item(menu, qtbot, 0)

        assert mouse_when_chosen == [before]
        menu._delete()

    def test_closing_without_a_choice_leaves_the_mouse(
        self, menu: RadialMenu, qtbot: QtBot
    ) -> None:
        moved = QPoint(*screen_center()) + QPoint(10, 10)
        QCursor.setPos(QPoint(*screen_center()))
        menu.open()
        QCursor.setPos(moved)

        click_item(menu, qtbot, CENTER)

        assert QCursor.pos() == moved

    def test_disabled_items_cant_be_chosen(
        self, menu: RadialMenu, recorder: Recorder, qtbot: QtBot
    ) -> None:
        menu.open(screen_center())

        click_item(menu, qtbot, 3)

        assert menu.is_open
        assert recorder.events == []

    def test_sub_items_show_and_center_goes_back(
        self, menu: RadialMenu, recorder: Recorder, qtbot: QtBot
    ) -> None:
        menu.open(screen_center())

        click_item(menu, qtbot, 2)
        assert menu._window.shown == WAYPOINT.items
        assert menu._window.in_submenu

        click_item(menu, qtbot, CENTER)
        assert menu._window.shown == tuple(ITEMS)
        assert recorder.events == []

        click_item(menu, qtbot, 2)
        click_item(menu, qtbot, 1)
        assert recorder.events == ["closed", 2]

    def test_sub_items_can_lead_back_to_each_other(self, qtbot: QtBot) -> None:
        def town() -> list[RadialItem]:
            return [RadialItem("Hideout", items=hideout)]

        def hideout() -> list[RadialItem]:
            return [RadialItem("Town", items=town)]

        menu = RadialMenu(town(), on_chosen=lambda item: None)
        qtbot.addWidget(menu._window)
        menu.open(screen_center())

        shown = []
        for clicked in (0, 0, CENTER, CENTER):
            click_item(menu, qtbot, clicked)
            shown.append(menu._window.shown[0].label)

        assert shown == ["Town", "Hideout", "Town", "Hideout"]
        assert not menu._window.in_submenu

    @pytest.mark.parametrize("where", [CENTER, None], ids=["center", "outside"])
    def test_click_in_center_or_outside_closes(
        self, menu: RadialMenu, recorder: Recorder, qtbot: QtBot, where: int | None
    ) -> None:
        menu.open(screen_center())

        click_item(menu, qtbot, where)

        assert not menu.is_open
        assert recorder.events == ["closed"]

    def test_other_buttons_do_nothing(
        self, menu: RadialMenu, recorder: Recorder, qtbot: QtBot
    ) -> None:
        menu.open(screen_center())

        qtbot.mouseClick(menu._window, Qt.MouseButton.RightButton, pos=QPoint(2, 2))

        assert menu.is_open

    def test_escape_goes_back_then_closes(
        self, menu: RadialMenu, recorder: Recorder, qtbot: QtBot
    ) -> None:
        menu.open(screen_center())
        click_item(menu, qtbot, 2)

        qtbot.keyClick(menu._window, Qt.Key.Key_Escape)
        assert menu.is_open
        assert not menu._window.in_submenu

        qtbot.keyClick(menu._window, Qt.Key.Key_A)
        qtbot.keyClick(menu._window, Qt.Key.Key_Escape)
        assert not menu.is_open
        assert recorder.events == ["closed"]

    def test_switching_windows_closes(
        self, menu: RadialMenu, recorder: Recorder
    ) -> None:
        menu.open(screen_center())

        QApplication.sendEvent(menu._window, QEvent(QEvent.Type.ActivationChange))

        assert not menu.is_open
        assert recorder.events == ["closed"]

    def test_hovering_marks_the_item(self, menu: RadialMenu, qtbot: QtBot) -> None:
        menu.open(screen_center())
        window = menu._window
        x, y = item_center(0, 4)
        top = QPointF(window.rect().center()) + QPointF(x, y)

        for _ in range(2):  # The second move changes nothing.
            QApplication.sendEvent(
                window,
                QMouseEvent(
                    QEvent.Type.MouseMove,
                    top,
                    window.mapToGlobal(top),
                    Qt.MouseButton.NoButton,
                    Qt.MouseButton.NoButton,
                    Qt.KeyboardModifier.NoModifier,
                ),
            )

        assert window.hovered == 0
        assert not window.grab().isNull()

    def test_close_and_change_items(self, menu: RadialMenu, recorder: Recorder) -> None:
        menu.close()
        assert recorder.events == []

        menu.open(screen_center())
        menu.items = [RadialItem("Only")]
        assert [item.label for item in menu.items] == ["Only"]

        menu.close()
        assert recorder.events == ["closed"]

    def test_paints_the_ring(self, menu: RadialMenu, qtbot: QtBot) -> None:
        menu.open(screen_center())
        assert not menu._window.grab().isNull()

        click_item(menu, qtbot, 2)
        menu._window.hovered = CENTER

        assert not menu._window.grab().isNull()
