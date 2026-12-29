from collections.abc import Callable, Mapping, Set

import pytest
from PySide6.QtCore import QEvent, QPoint, QRect, QSize, Qt
from PySide6.QtGui import QGuiApplication, QScreen
from PySide6.QtWidgets import (
    QApplication,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QScrollBar,
    QStyle,
    QStyleOptionSlider,
    QVBoxLayout,
    QWidget,
)
from pytestqt.qtbot import QtBot

from poetk import theme
from poetk.overlay import (
    Overlay,
    OverlayMode,
    OverlayPanel,
    Position,
    Size,
)
from poetk.overlay._menu import _PanelMenu
from poetk.overlay._panel import _Emblem
from poetk.overlay._style import _ICONS, _SCROLL_BAR_GAP, _SCROLL_BAR_WIDTH
from poetk.radial_menu import RadialItem


def options_button(overlay: Overlay) -> QPushButton:
    button = overlay.window.findChild(QPushButton, "optionsButton")
    assert button is not None
    return button


def ignores_input(overlay: Overlay) -> bool:
    """Whether Qt lets input pass through the overlay window."""
    handle = overlay.window.windowHandle()
    flags = overlay.window.windowFlags() if handle is None else handle.flags()
    return bool(flags & Qt.WindowType.WindowTransparentForInput)


def application() -> QGuiApplication:
    app = QGuiApplication.instance()
    assert isinstance(app, QGuiApplication)
    return app


def background_alpha(overlay: Overlay) -> float:
    """How opaque the empty overlay background ends up on screen, of 255."""
    background = overlay.window.grab().toImage().pixelColor(QPoint(1, 1))
    return background.alpha()


class TestMode:
    def test_starts_passive(self, overlay: Overlay) -> None:
        assert overlay.mode is OverlayMode.PASSIVE

    def test_toggle_switches_between_modes(self, overlay: Overlay) -> None:
        overlay.toggle_mode()
        assert overlay.mode is OverlayMode.INTERACTIVE

        overlay.toggle_mode()
        assert overlay.mode is OverlayMode.PASSIVE

    def test_handlers_receive_new_mode(self, overlay: Overlay) -> None:
        modes: list[OverlayMode] = []
        overlay.on_mode_changed(modes.append)

        overlay.mode = OverlayMode.INTERACTIVE

        assert modes == [OverlayMode.INTERACTIVE]

    def test_setting_the_current_mode_notifies_nobody(self, overlay: Overlay) -> None:
        modes: list[OverlayMode] = []
        overlay.on_mode_changed(modes.append)

        overlay.mode = OverlayMode.PASSIVE

        assert modes == []

    def test_passive_mode_lets_input_through(self, overlay: Overlay) -> None:
        assert ignores_input(overlay)

    def test_interactive_mode_accepts_input(self, overlay: Overlay) -> None:
        overlay.show()

        overlay.mode = OverlayMode.INTERACTIVE

        assert not ignores_input(overlay)
        assert overlay.window.isVisible()

    def test_passive_mode_lets_input_through_again(self, overlay: Overlay) -> None:
        overlay.show()
        overlay.mode = OverlayMode.INTERACTIVE

        overlay.mode = OverlayMode.PASSIVE

        assert ignores_input(overlay)

    def test_switching_mode_does_not_hide_the_window(
        self, overlay: Overlay, qtbot: QtBot
    ) -> None:
        # Hiding and showing the window again flickers.
        overlay.show()
        qtbot.waitExposed(overlay.window)
        handle = overlay.window.windowHandle()
        assert handle is not None
        visibility: list[bool] = []
        handle.visibleChanged.connect(visibility.append)

        overlay.toggle_mode()
        overlay.toggle_mode()

        assert visibility == []

    def test_switching_mode_does_not_move_the_panels(
        self, overlay: Overlay, qtbot: QtBot
    ) -> None:
        panel = overlay.add_panel("Area")
        overlay.show()
        qtbot.waitExposed(overlay.window)
        passive_position = panel.frame.pos()

        overlay.mode = OverlayMode.INTERACTIVE
        qtbot.wait(10)

        assert panel.frame.pos() == passive_position

    def test_removed_handler_is_not_called(self, overlay: Overlay) -> None:
        modes: list[OverlayMode] = []
        remove = overlay.on_mode_changed(modes.append)

        remove()
        overlay.toggle_mode()

        assert modes == []


class TestPanels:
    def test_panels_take_the_themes_colors(self, overlay: Overlay) -> None:
        panel = overlay.add_panel("Area")
        azure = theme.THEMES[theme.ThemeName.AZURE]

        theme._set_current(azure)

        assert azure.accent in panel.frame.styleSheet()

    def test_added_panels_are_listed_in_order(self, overlay: Overlay) -> None:
        first = overlay.add_panel("First")
        second = overlay.add_panel("Second")

        assert overlay.panels == [first, second]

    def test_removed_panel_is_no_longer_listed(self, overlay: Overlay) -> None:
        panel = overlay.add_panel("Temporary")

        overlay.remove_panel(panel)

        assert overlay.panels == []

    def test_label_can_be_updated_later(self, overlay: Overlay) -> None:
        label = overlay.add_panel("Area").add_label("Waiting...")

        label.setText("G1_4")

        assert label.text() == "G1_4"

    def test_clear_removes_all_widgets(self, overlay: Overlay) -> None:
        panel = overlay.add_panel("Area")
        panel.add_label("one")
        panel.add_widget(QLabel("two"))

        panel.clear()

        assert panel.widgets == []

    def test_title_can_be_changed(self, overlay: Overlay) -> None:
        panel = overlay.add_panel("Area")

        panel.title = "Area (Clearfell)"

        title = panel.frame.findChild(QLabel, "title")
        assert title is not None
        assert title.text() == "Area (Clearfell)"
        assert panel.title == "Area (Clearfell)"

    def test_disabled_buttons_look_disabled(self, overlay: Overlay) -> None:
        button = QPushButton("Save")
        overlay.add_panel("Editor").add_widget(button)
        enabled = button.grab().toImage()

        button.setEnabled(False)

        assert button.grab().toImage() != enabled


class TestPanelLook:
    @pytest.fixture
    def panel(self, overlay: Overlay) -> OverlayPanel:
        return overlay.add_panel("Area")

    @staticmethod
    def emblem(panel: OverlayPanel) -> _Emblem:
        emblem = panel.frame.findChild(_Emblem)
        assert emblem is not None
        return emblem

    def test_the_title_starts_with_the_panels_icon(self, panel: OverlayPanel) -> None:
        diamond = self.emblem(panel).grab().toImage()

        panel.icon = _ICONS / "gear.svg"

        assert self.emblem(panel).icon is not None
        assert self.emblem(panel).grab().toImage() != diamond

    def test_the_title_starts_with_a_diamond_without_an_icon(
        self, panel: OverlayPanel
    ) -> None:
        panel.icon = _ICONS / "gear.svg"

        panel.icon = None

        assert self.emblem(panel).icon is None

    def test_the_icon_sits_in_a_medallion_in_interactive_mode(
        self, overlay: Overlay, panel: OverlayPanel
    ) -> None:
        passive = self.emblem(panel).grab().toImage()

        overlay.mode = OverlayMode.INTERACTIVE

        assert self.emblem(panel).interactive
        assert self.emblem(panel).grab().toImage() != passive

    @pytest.mark.parametrize("mode", list(OverlayMode))
    def test_the_frame_is_the_same_on_both_sides(
        self, overlay: Overlay, panel: OverlayPanel, mode: OverlayMode
    ) -> None:
        overlay.mode = mode
        image = panel.frame.grab().toImage()

        # The rows below the content show only the frame and its corner marks.
        # Qt rounds the border's own corners a little unevenly, so they're
        # left out.
        corner = 4
        width = image.width()
        for y in range(image.height() - 5, image.height()):
            row = [image.pixelColor(x, y) for x in range(corner, width - corner)]
            assert row == row[::-1]

    def test_the_title_is_in_the_middle_of_its_bar(self, panel: OverlayPanel) -> None:
        panel.add_label("Clearfell")
        panel._fit_size()

        title = panel._title_row.geometry()
        below_border = title.top() - 1
        above_line = panel.frame._title_line_height() - (title.bottom() + 1)
        assert below_border == above_line

    def test_the_title_is_as_far_from_both_sides(self, panel: OverlayPanel) -> None:
        panel.add_label("Clearfell")
        panel._fit_size()

        title = panel._title_row.geometry()
        assert panel.frame.width() - 1 - title.right() == title.left()

    def test_content_is_as_far_below_the_title_line_as_from_the_border(
        self, panel: OverlayPanel
    ) -> None:
        label = panel.add_label("Clearfell")
        panel._fit_size()

        below_line = label.y() - (panel.frame._title_line_height() + 1)
        inside_border = label.x() - 1
        assert below_line == inside_border

    def test_the_frame_fades_in_passive_mode(
        self, overlay: Overlay, panel: OverlayPanel
    ) -> None:
        overlay.mode = OverlayMode.INTERACTIVE
        interactive = panel.frame.grab().toImage()

        overlay.mode = OverlayMode.PASSIVE

        assert panel.frame.grab().toImage() != interactive


class TestPanelBackground:
    @pytest.fixture
    def panel(self, overlay: Overlay) -> OverlayPanel:
        return overlay.add_panel("Area")

    def test_background_has_the_chosen_opacity(self, panel: OverlayPanel) -> None:
        azure = theme.THEMES[theme.ThemeName.AZURE]
        panel.background_opacity = 0.5

        theme._set_current(azure)

        assert theme.translucent(azure.background, 128) in panel.frame.styleSheet()

    def test_text_has_no_shadow_on_a_solid_background(
        self, panel: OverlayPanel
    ) -> None:
        panel.background_opacity = 0.8

        effect = panel.frame.graphicsEffect()
        assert panel.shadow == 0
        assert effect is not None
        assert not effect.isEnabled()

    @pytest.mark.parametrize(("opacity", "shadow"), [(0.0, 1.0), (0.25, 0.5)])
    def test_text_gets_a_shadow_on_a_faint_background(
        self, panel: OverlayPanel, opacity: float, shadow: float
    ) -> None:
        panel.background_opacity = opacity

        effect = panel.frame.graphicsEffect()
        assert panel.shadow == shadow
        assert isinstance(effect, QGraphicsDropShadowEffect)
        assert effect.color().alphaF() == pytest.approx(shadow, abs=0.01)

    def test_faded_panel_has_no_shadow(self, panel: OverlayPanel) -> None:
        panel.background_opacity = 0.0

        panel.faded = True
        assert isinstance(panel.frame.graphicsEffect(), QGraphicsOpacityEffect)

        panel.faded = False
        assert isinstance(panel.frame.graphicsEffect(), QGraphicsDropShadowEffect)


class TestScrollBars:
    @pytest.fixture
    def bar(self, overlay: Overlay, qtbot: QtBot) -> QScrollBar:
        """The scroll bar of a long list on a panel."""
        area = QScrollArea()
        area.setWidget(QLabel("A line\n" * 100))
        overlay.add_panel("Area").add_widget(area)
        overlay.window.show()
        qtbot.waitUntil(area.verticalScrollBar().isVisible)
        return area.verticalScrollBar()

    def test_bar_keeps_its_distance_from_what_it_scrolls(self, bar: QScrollBar) -> None:
        assert bar.width() == _SCROLL_BAR_GAP + _SCROLL_BAR_WIDTH

    @pytest.mark.parametrize(
        "arrow",
        [QStyle.SubControl.SC_ScrollBarAddLine, QStyle.SubControl.SC_ScrollBarSubLine],
    )
    def test_bar_has_no_arrows(self, bar: QScrollBar, arrow: QStyle.SubControl) -> None:
        option = QStyleOptionSlider()
        bar.initStyleOption(option)

        rect = bar.style().subControlRect(
            QStyle.ComplexControl.CC_ScrollBar, option, arrow, bar
        )

        assert rect.isEmpty()


class TestWindow:
    def test_show_covers_the_primary_screen(self, overlay: Overlay) -> None:
        overlay.show()

        screen = overlay.window.screen().geometry()
        assert overlay.window.geometry() == screen
        assert overlay.screen is QGuiApplication.primaryScreen()

    def test_stays_as_large_as_its_screen_with_panels_too_large_for_it(
        self, overlay: Overlay, qtbot: QtBot
    ) -> None:
        panel = overlay.add_panel("Area")
        large = QWidget()
        large.setMinimumSize(100_000, 100_000)
        panel.add_widget(large)

        overlay.show()
        qtbot.wait(10)

        assert overlay.window.geometry() == overlay.screen.geometry()

    def test_panels_too_large_for_the_screen_keep_their_titles_on_it(
        self, overlay: Overlay, qtbot: QtBot
    ) -> None:
        # Three of them are higher than the screen, in each column.
        panels = [
            *(overlay.add_panel(f"Panel {number}") for number in range(3)),
            *(overlay.add_panel(f"On demand {n}", on_demand=True) for n in range(3)),
        ]
        for panel in panels:
            large = QWidget()
            large.setMinimumSize(500, 500)
            panel.add_widget(large)
            overlay.open_panel(panel)

        overlay.show()
        qtbot.wait(10)

        for panel in panels:
            title = panel.frame.findChild(QLabel, "title")
            assert title is not None
            on_screen = QRect(title.mapToGlobal(QPoint(0, 0)), title.size())
            assert overlay.screen.geometry().contains(on_screen), panel.title

    def test_moves_to_another_screen(
        self, overlay: Overlay, other_screen: QScreen
    ) -> None:
        panel = overlay.add_panel("Area", "area")
        overlay.restore_panel_positions({"area": (700, 700)})
        overlay.show()

        overlay.screen = other_screen

        assert overlay.window.geometry() == other_screen.geometry()
        assert overlay.window.rect().contains(panel.frame.geometry())

    def test_follows_the_size_of_its_screen(self, overlay: Overlay) -> None:
        panel = overlay.add_panel("Area", "area")
        overlay.restore_panel_positions({"area": (500, 400)})
        layer = QWidget()
        overlay.add_layer(layer)
        overlay.show()
        smaller = QRect(0, 0, 320, 240)

        overlay.screen.geometryChanged.emit(smaller)

        assert overlay.window.geometry() == smaller
        assert overlay.window.rect().contains(panel.frame.geometry())
        assert layer.geometry() == overlay.window.rect()

    def test_moves_to_the_primary_screen_when_its_screen_is_removed(
        self, overlay: Overlay, other_screen: QScreen
    ) -> None:
        overlay.screen = other_screen

        application().screenRemoved.emit(other_screen)

        assert overlay.screen is QGuiApplication.primaryScreen()
        assert overlay.window.geometry() == overlay.screen.geometry()

    def test_stays_when_another_screen_is_removed(
        self, overlay: Overlay, other_screen: QScreen
    ) -> None:
        application().screenRemoved.emit(other_screen)

        assert overlay.screen is QGuiApplication.primaryScreen()

    def test_panels_get_the_passive_background_opacity(self, overlay: Overlay) -> None:
        before = overlay.add_panel("Before")

        overlay.passive_background_opacity = 0.5
        after = overlay.add_panel("After")

        assert overlay.passive_background_opacity == 0.5
        assert before.background_opacity == after.background_opacity == 0.5

    def test_interactive_mode_has_its_own_background_opacity(
        self, overlay: Overlay
    ) -> None:
        panel = overlay.add_panel("Area")
        overlay.passive_background_opacity = 0.5
        overlay.interactive_background_opacity = 0.8

        overlay.mode = OverlayMode.INTERACTIVE
        assert overlay.interactive_background_opacity == 0.8
        assert panel.background_opacity == 0.8

        overlay.mode = OverlayMode.PASSIVE
        assert panel.background_opacity == 0.5

    def test_temporary_panel_has_the_interactive_background_opacity(
        self, overlay: Overlay
    ) -> None:
        overlay.passive_background_opacity = 0.5
        overlay.interactive_background_opacity = 0.8
        check = overlay.add_panel("Check", temporary=True)

        overlay.open_panel(check, (10, 10))

        assert check.background_opacity == 0.8

    @pytest.mark.parametrize("mode", list(OverlayMode))
    def test_background_is_never_fully_transparent(
        self, overlay: Overlay, mode: OverlayMode
    ) -> None:
        # Windows lets clicks on fully transparent pixels fall through.
        overlay.passive_background_opacity = 0.0
        overlay.interactive_background_opacity = 0.0

        overlay.mode = mode

        assert background_alpha(overlay) >= 1

    def test_interactive_mode_darkens_the_game(self, overlay: Overlay) -> None:
        passive = background_alpha(overlay)

        overlay.mode = OverlayMode.INTERACTIVE

        assert passive < 2
        assert background_alpha(overlay) == pytest.approx(110, abs=3)

    def test_passive_mode_stops_darkening(self, overlay: Overlay) -> None:
        overlay.mode = OverlayMode.INTERACTIVE

        overlay.mode = OverlayMode.PASSIVE

        assert background_alpha(overlay) < 2


class TestGameFocus:
    def test_hides_while_game_is_not_focused(self, overlay: Overlay) -> None:
        overlay.show()

        overlay.game_focused = False
        assert not overlay.window.isVisible()

        overlay.game_focused = True
        assert overlay.window.isVisible()

    def test_show_waits_for_game_focus(self, overlay: Overlay) -> None:
        overlay.game_focused = False

        overlay.show()

        assert not overlay.window.isVisible()
        assert not overlay.game_focused

    def test_regained_focus_does_not_show_an_unshown_overlay(
        self, overlay: Overlay
    ) -> None:
        overlay.game_focused = False

        overlay.game_focused = True

        assert not overlay.window.isVisible()

    def test_losing_focus_returns_to_passive_mode(self, overlay: Overlay) -> None:
        overlay.show()
        overlay.mode = OverlayMode.INTERACTIVE

        overlay.game_focused = False

        assert overlay.mode is OverlayMode.PASSIVE

    def test_no_interactive_mode_without_focus(self, overlay: Overlay) -> None:
        overlay.show()
        overlay.game_focused = False

        overlay.toggle_mode()

        assert overlay.mode is OverlayMode.PASSIVE


class TestBackgroundClick:
    @pytest.fixture
    def interactive(self, overlay: Overlay, qtbot: QtBot) -> Overlay:
        overlay.show()
        overlay.mode = OverlayMode.INTERACTIVE
        qtbot.waitExposed(overlay.window)
        return overlay

    def test_returns_to_passive_mode(self, interactive: Overlay, qtbot: QtBot) -> None:
        center = interactive.window.rect().center()

        qtbot.mouseClick(interactive.window, Qt.MouseButton.LeftButton, pos=center)

        assert interactive.mode is OverlayMode.PASSIVE

    def test_waits_for_the_release(self, interactive: Overlay, qtbot: QtBot) -> None:
        # In passive mode the release would go to the game, and Qt would think
        # the button is still held: other windows, like a radial menu, would
        # then get no mouse moves.
        center = interactive.window.rect().center()

        qtbot.mousePress(interactive.window, Qt.MouseButton.LeftButton, pos=center)
        assert interactive.mode is OverlayMode.INTERACTIVE

        qtbot.mouseRelease(interactive.window, Qt.MouseButton.LeftButton, pos=center)
        assert interactive.mode is OverlayMode.PASSIVE

    def test_click_on_a_panel_stays_interactive(
        self, interactive: Overlay, qtbot: QtBot
    ) -> None:
        label = interactive.add_panel("Area").add_label("G1_4")
        qtbot.wait(10)

        qtbot.mouseClick(label, Qt.MouseButton.LeftButton)

        assert interactive.mode is OverlayMode.INTERACTIVE

    def test_click_on_options_icon_stays_interactive(
        self, interactive: Overlay, qtbot: QtBot
    ) -> None:
        qtbot.mouseClick(options_button(interactive), Qt.MouseButton.LeftButton)

        assert interactive.mode is OverlayMode.INTERACTIVE


class TestOptionsIcon:
    def test_is_only_visible_in_interactive_mode(self, overlay: Overlay) -> None:
        overlay.show()
        button = options_button(overlay)

        assert not button.isVisible()
        overlay.mode = OverlayMode.INTERACTIVE
        assert button.isVisible()

    def test_shows_the_gear_icon(self, overlay: Overlay) -> None:
        button = options_button(overlay)

        assert not button.icon().isNull()
        assert button.text() == ""

    def test_click_passes_nothing_to_the_handler(
        self, overlay: Overlay, qtbot: QtBot
    ) -> None:
        received: list[object] = []

        def handler(argument: object = "nothing") -> None:
            received.append(argument)

        overlay.on_options_requested(handler)
        overlay.show()
        overlay.mode = OverlayMode.INTERACTIVE

        qtbot.mouseClick(options_button(overlay), Qt.MouseButton.LeftButton)

        assert received == ["nothing"]

    def test_click_requests_options(self, overlay: Overlay, qtbot: QtBot) -> None:
        requests: list[None] = []
        overlay.on_options_requested(lambda: requests.append(None))
        overlay.show()
        overlay.mode = OverlayMode.INTERACTIVE

        qtbot.mouseClick(options_button(overlay), Qt.MouseButton.LeftButton)

        assert requests == [None]


def drag(
    qtbot: QtBot,
    frame: QWidget,
    offset: QPoint,
    button: Qt.MouseButton = Qt.MouseButton.LeftButton,
) -> None:
    """Press ``button`` on the panel's title, move by ``offset``, and release."""
    title = frame.findChild(QLabel, "title")
    assert isinstance(title, QLabel)
    grab = QPoint(5, 5)
    qtbot.mousePress(title, button, pos=grab)
    qtbot.mouseMove(title, grab + offset)
    qtbot.mouseRelease(title, button, pos=grab + offset)


class TestDragging:
    @pytest.fixture
    def panel(self, overlay: Overlay, qtbot: QtBot) -> OverlayPanel:
        panel = overlay.add_panel("Area")
        panel.add_label("G1_4")
        overlay.show()
        overlay.mode = OverlayMode.INTERACTIVE
        qtbot.waitExposed(overlay.window)
        return panel

    def test_title_drag_moves_panel(self, panel: OverlayPanel, qtbot: QtBot) -> None:
        start = panel.frame.pos()

        drag(qtbot, panel.frame, QPoint(300, 200))

        assert panel.frame.pos() == start + QPoint(300, 200)

    def test_right_button_does_not_move_panel(
        self, panel: OverlayPanel, qtbot: QtBot
    ) -> None:
        start = panel.frame.pos()

        drag(qtbot, panel.frame, QPoint(300, 200), Qt.MouseButton.RightButton)

        assert panel.frame.pos() == start

    def test_panel_stays_on_the_overlay(
        self, overlay: Overlay, panel: OverlayPanel, qtbot: QtBot
    ) -> None:
        drag(qtbot, panel.frame, QPoint(-500, -500))

        assert panel.frame.pos() == QPoint(0, 0)

    def test_moved_panel_keeps_its_position(
        self, overlay: Overlay, panel: OverlayPanel, qtbot: QtBot
    ) -> None:
        drag(qtbot, panel.frame, QPoint(300, 200))
        moved_to = panel.frame.pos()

        new_panel = overlay.add_panel("New")
        panel.add_label("another line")
        qtbot.wait(10)

        assert panel.frame.pos() == moved_to
        assert new_panel.frame.isVisible()

    def test_moved_panel_grows_with_its_content(
        self, panel: OverlayPanel, qtbot: QtBot
    ) -> None:
        drag(qtbot, panel.frame, QPoint(300, 200))
        height = panel.frame.height()

        panel.add_label("another line")
        qtbot.wait(10)

        assert panel.frame.height() > height

    def test_options_panel_can_be_moved(
        self, overlay: Overlay, panel: OverlayPanel, qtbot: QtBot
    ) -> None:
        options = QLabel("options")
        overlay.show_options(options)
        qtbot.wait(10)
        frame = options.parentWidget()
        assert frame is not None
        start = frame.pos()

        drag(qtbot, frame, QPoint(-100, 100))

        assert frame.pos() == start + QPoint(-100, 100)


class TestRememberedPositions:
    @pytest.fixture
    def interactive(self, overlay: Overlay, qtbot: QtBot) -> Overlay:
        overlay.show()
        overlay.mode = OverlayMode.INTERACTIVE
        qtbot.waitExposed(overlay.window)
        return overlay

    def test_panel_id_defaults_to_title(self, overlay: Overlay) -> None:
        assert overlay.add_panel("Area").id == "Area"

    def test_dropping_a_panel_reports_all_positions(
        self, interactive: Overlay, qtbot: QtBot
    ) -> None:
        panel = interactive.add_panel("Area", "area")
        reports: list[Mapping[str, Position]] = []
        interactive.on_panels_moved(reports.append)

        drag(qtbot, panel.frame, QPoint(300, 200))

        moved_to = (panel.frame.x(), panel.frame.y())
        assert reports == [{"area": moved_to}]
        assert interactive.panel_positions == {"area": moved_to}

    def test_removed_handler_is_not_called(
        self, interactive: Overlay, qtbot: QtBot
    ) -> None:
        panel = interactive.add_panel("Area")
        reports: list[Mapping[str, Position]] = []
        remove = interactive.on_panels_moved(reports.append)

        remove()
        drag(qtbot, panel.frame, QPoint(300, 200))

        assert reports == []

    def test_restores_panels_added_later(self, overlay: Overlay) -> None:
        overlay.restore_panel_positions({"area": (300, 200)})
        overlay.show()

        panel = overlay.add_panel("Area", "area")

        assert panel.frame.pos() == QPoint(300, 200)

    def test_restores_existing_panels(self, overlay: Overlay) -> None:
        panel = overlay.add_panel("Area", "area")
        overlay.show()

        overlay.restore_panel_positions({"area": (300, 200)})

        assert panel.frame.pos() == QPoint(300, 200)
        assert overlay.panel_positions == {"area": (300, 200)}

    def test_restored_panel_stays_on_a_smaller_screen(self, overlay: Overlay) -> None:
        overlay.restore_panel_positions({"area": (100_000, 100_000)})
        panel = overlay.add_panel("Area", "area")

        overlay.show()

        assert overlay.window.rect().contains(panel.frame.geometry())

    def test_panel_too_large_for_the_screen_keeps_its_title_on_it(
        self, overlay: Overlay, qtbot: QtBot
    ) -> None:
        overlay.restore_panel_positions({"area": (300, 200)})
        panel = overlay.add_panel("Area", "area")
        large = QWidget()
        large.setMinimumSize(100_000, 100_000)
        panel.add_widget(large)

        overlay.show()
        qtbot.wait(10)

        assert panel.frame.pos() == QPoint(0, 0)

    def test_moved_panel_stays_on_the_screen_as_it_grows(
        self, interactive: Overlay, qtbot: QtBot
    ) -> None:
        bottom_right = interactive.window.rect().bottomRight()
        interactive.restore_panel_positions({"area": (bottom_right.x(), 0)})
        panel = interactive.add_panel("Area", "area")
        qtbot.wait(10)

        wide = QWidget()
        wide.setFixedWidth(400)
        panel.add_widget(wide)
        qtbot.wait(10)

        assert interactive.window.rect().contains(panel.frame.geometry())

    def test_moved_panel_returns_to_its_place_as_it_shrinks(
        self, interactive: Overlay, qtbot: QtBot
    ) -> None:
        interactive.restore_panel_positions({"area": (300, 200)})
        panel = interactive.add_panel("Area", "area")
        wide = QWidget()
        wide.setFixedWidth(interactive.window.width())
        panel.add_widget(wide)
        qtbot.wait(10)

        wide.setFixedWidth(100)
        qtbot.wait(10)

        assert panel.frame.pos() == QPoint(300, 200)

    def test_reset_returns_panels_to_their_automatic_places(
        self, interactive: Overlay, qtbot: QtBot
    ) -> None:
        first = interactive.add_panel("First")
        second = interactive.add_panel("Second")
        qtbot.wait(10)
        defaults = [first.frame.geometry(), second.frame.geometry()]
        reports: list[Mapping[str, Position]] = []
        interactive.on_panels_moved(reports.append)
        drag(qtbot, first.frame, QPoint(300, 200))

        interactive.reset_panel_positions()
        qtbot.wait(10)

        assert [first.frame.geometry(), second.frame.geometry()] == defaults
        assert interactive.panel_positions == {}
        assert reports[-1] == {}

    def test_reset_returns_the_options_panel(
        self, interactive: Overlay, qtbot: QtBot
    ) -> None:
        options = QLabel("options")
        interactive.show_options(options)
        qtbot.wait(10)
        frame = options.parentWidget()
        assert frame is not None
        default = frame.geometry()
        drag(qtbot, frame, QPoint(-300, 200))

        interactive.reset_panel_positions()
        qtbot.wait(10)

        assert frame.geometry() == default

    def test_restores_the_options_panel(self, interactive: Overlay) -> None:
        interactive.restore_panel_positions({"options": (50, 60)})
        options = QLabel("options")

        interactive.show_options(options)

        frame = options.parentWidget()
        assert frame is not None
        assert frame.pos() == QPoint(50, 60)


def hover(widget: QWidget) -> None:
    QApplication.sendEvent(widget, QEvent(QEvent.Type.Enter))


def unhover(widget: QWidget) -> None:
    QApplication.sendEvent(widget, QEvent(QEvent.Type.Leave))


class TestPanelMenu:
    @pytest.fixture
    def interactive(self, overlay: Overlay, qtbot: QtBot) -> Overlay:
        overlay.show()
        overlay.mode = OverlayMode.INTERACTIVE
        qtbot.waitExposed(overlay.window)
        return overlay

    @pytest.fixture
    def menu(self, overlay: Overlay) -> _PanelMenu:
        menu = overlay.window.findChild(_PanelMenu)
        assert menu is not None
        return menu

    @pytest.fixture
    def panel(self, interactive: Overlay, qtbot: QtBot) -> OverlayPanel:
        panel = interactive.add_panel("Area")
        qtbot.wait(10)
        return panel

    def test_hovering_a_panel_shows_the_menu_next_to_it(
        self, panel: OverlayPanel, menu: _PanelMenu
    ) -> None:
        hover(panel.frame)

        assert menu.panel is panel
        assert menu.x() > panel.frame.geometry().right()
        assert menu.y() == panel.frame.y()

    def test_options_button_is_hidden_for_panels_without_options(
        self, panel: OverlayPanel, menu: _PanelMenu
    ) -> None:
        hover(panel.frame)

        assert menu.options_button.isHidden()

    def test_options_button_opens_the_panels_options(
        self, interactive: Overlay, panel: OverlayPanel, menu: _PanelMenu
    ) -> None:
        opened: list[OverlayPanel] = []

        def options_for(shown: OverlayPanel) -> Callable[[], None]:
            return lambda: opened.append(shown)

        interactive.panel_options = options_for
        hover(panel.frame)

        menu.options_button.click()

        assert opened == [panel]
        assert interactive.panel_options is options_for

    def test_options_button_is_the_topmost(
        self, interactive: Overlay, panel: OverlayPanel, menu: _PanelMenu
    ) -> None:
        interactive.panel_options = lambda shown: lambda: None

        hover(panel.frame)

        assert menu.options_button.y() < menu.hide_button.y() < menu.reset_button.y()

    def test_buttons_show_icons(
        self, interactive: Overlay, panel: OverlayPanel, menu: _PanelMenu
    ) -> None:
        interactive.panel_options = lambda shown: lambda: None

        hover(panel.frame)

        for button in (menu.options_button, menu.hide_button, menu.reset_button):
            assert not button.icon().isNull()
            assert button.text() == ""

    def test_menu_is_left_of_a_panel_at_the_right_edge(
        self, interactive: Overlay, menu: _PanelMenu, qtbot: QtBot
    ) -> None:
        interactive.restore_panel_positions({"Area": (100_000, 100)})
        panel = interactive.add_panel("Area")
        qtbot.wait(10)

        hover(panel.frame)

        assert menu.geometry().right() < panel.frame.x()

    def test_leaving_the_panel_hides_the_menu(
        self, panel: OverlayPanel, menu: _PanelMenu, qtbot: QtBot
    ) -> None:
        hover(panel.frame)

        unhover(panel.frame)

        qtbot.waitUntil(lambda: menu.panel is None)

    def test_menu_stays_while_moving_from_panel_to_menu(
        self, panel: OverlayPanel, menu: _PanelMenu, qtbot: QtBot
    ) -> None:
        hover(panel.frame)

        unhover(panel.frame)
        hover(menu)
        qtbot.wait(400)

        assert menu.panel is panel

    def test_menu_stays_when_entered_before_leaving_the_panel(
        self, panel: OverlayPanel, menu: _PanelMenu, qtbot: QtBot
    ) -> None:
        hover(panel.frame)

        hover(menu)
        unhover(panel.frame)
        qtbot.wait(400)

        assert menu.panel is panel

    def test_leaving_the_menu_hides_it(
        self, panel: OverlayPanel, menu: _PanelMenu, qtbot: QtBot
    ) -> None:
        hover(panel.frame)
        unhover(panel.frame)
        hover(menu)

        unhover(menu)

        qtbot.waitUntil(lambda: menu.panel is None)

    def test_reset_is_disabled_for_a_panel_in_its_automatic_place(
        self, panel: OverlayPanel, menu: _PanelMenu
    ) -> None:
        hover(panel.frame)

        assert not menu.reset_button.isEnabled()

    def test_reset_moves_only_the_hovered_panel_back(
        self, interactive: Overlay, menu: _PanelMenu, qtbot: QtBot
    ) -> None:
        first = interactive.add_panel("First")
        second = interactive.add_panel("Second")
        qtbot.wait(10)
        first_default = first.frame.pos()
        drag(qtbot, first.frame, QPoint(300, 200))
        drag(qtbot, second.frame, QPoint(300, 400))
        reports: list[Mapping[str, Position]] = []
        interactive.on_panels_moved(reports.append)
        hover(first.frame)
        assert menu.reset_button.isEnabled()

        menu.reset_button.click()
        qtbot.wait(10)

        assert first.frame.pos() == first_default
        assert interactive.is_moved(second)
        assert reports == [interactive.panel_positions]
        assert list(interactive.panel_positions) == ["Second"]
        assert menu.panel is None

    def test_hiding_a_panel_hides_it_in_passive_mode_only(
        self, interactive: Overlay, panel: OverlayPanel, menu: _PanelMenu
    ) -> None:
        reports: list[Set[str]] = []
        interactive.on_panels_hidden(reports.append)
        hover(panel.frame)

        menu.hide_button.click()

        assert reports == [{"Area"}]
        assert panel.frame.isVisible()
        assert panel.faded
        assert menu.panel is panel
        interactive.mode = OverlayMode.PASSIVE
        assert not panel.frame.isVisible()
        interactive.mode = OverlayMode.INTERACTIVE
        assert panel.frame.isVisible()

    def test_showing_a_hidden_panel_again(
        self, interactive: Overlay, panel: OverlayPanel, menu: _PanelMenu
    ) -> None:
        interactive.restore_hidden_panels({"Area"})
        hover(panel.frame)
        assert menu.hide_button.isChecked()
        assert "Click to show it" in menu.hide_button.toolTip()
        assert not menu.hide_button.icon().isNull()

        menu.hide_button.click()

        assert interactive.hidden_panels == set()
        assert not panel.faded
        assert "Click to hide it" in menu.hide_button.toolTip()
        assert not menu.hide_button.icon().isNull()
        interactive.mode = OverlayMode.PASSIVE
        assert panel.frame.isVisible()

    def test_removed_hide_handler_is_not_called(
        self, interactive: Overlay, panel: OverlayPanel
    ) -> None:
        reports: list[Set[str]] = []
        remove = interactive.on_panels_hidden(reports.append)

        remove()
        interactive.set_hidden_when_passive(panel, True)

        assert reports == []

    def test_restored_hidden_panels_include_panels_added_later(
        self, overlay: Overlay
    ) -> None:
        overlay.restore_hidden_panels({"Area"})
        overlay.show()

        panel = overlay.add_panel("Area")

        assert not panel.frame.isVisible()
        assert overlay.is_hidden_when_passive(panel)

    def test_hidden_panel_keeps_its_space(self, overlay: Overlay, qtbot: QtBot) -> None:
        first = overlay.add_panel("First")
        second = overlay.add_panel("Second")
        overlay.show()
        qtbot.waitExposed(overlay.window)
        second_position = second.frame.pos()

        overlay.set_hidden_when_passive(first, True)
        qtbot.wait(10)

        assert second.frame.pos() == second_position

    def test_options_panel_cannot_be_hidden(
        self, interactive: Overlay, menu: _PanelMenu, qtbot: QtBot
    ) -> None:
        options = QLabel("options")
        interactive.show_options(options)
        qtbot.wait(10)
        frame = options.parentWidget()
        assert frame is not None

        hover(frame)

        assert menu.hide_button.isHidden()

    def test_menu_closes_while_dragging_and_returns_after(
        self, panel: OverlayPanel, menu: _PanelMenu, qtbot: QtBot
    ) -> None:
        hover(panel.frame)
        title = panel.frame.findChild(QLabel, "title")
        assert isinstance(title, QLabel)

        qtbot.mousePress(title, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))
        qtbot.mouseMove(title, QPoint(305, 205))
        assert menu.panel is None

        qtbot.mouseRelease(title, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))
        assert menu.panel is panel
        assert menu.x() > panel.frame.geometry().right()

    def test_menu_stays_closed_when_dropped_away_from_the_panel(
        self, panel: OverlayPanel, menu: _PanelMenu, qtbot: QtBot
    ) -> None:
        # At the edge of the overlay, the panel stops but the mouse moves on.
        hover(panel.frame)

        drag(qtbot, panel.frame, QPoint(-500, -500))

        assert menu.panel is None

    def test_passive_mode_closes_the_menu(
        self, interactive: Overlay, panel: OverlayPanel, menu: _PanelMenu
    ) -> None:
        hover(panel.frame)

        interactive.mode = OverlayMode.PASSIVE

        assert menu.panel is None

    def test_removing_the_panel_closes_the_menu(
        self, interactive: Overlay, panel: OverlayPanel, menu: _PanelMenu
    ) -> None:
        hover(panel.frame)

        interactive.remove_panel(panel)

        assert menu.panel is None

    def test_removing_another_panel_keeps_the_menu(
        self, interactive: Overlay, panel: OverlayPanel, menu: _PanelMenu
    ) -> None:
        other = interactive.add_panel("Other")
        hover(panel.frame)

        interactive.remove_panel(other)

        assert menu.panel is panel

    def test_closing_the_options_closes_their_menu(
        self, interactive: Overlay, menu: _PanelMenu, qtbot: QtBot
    ) -> None:
        options = QLabel("options")
        interactive.show_options(options)
        qtbot.wait(10)
        frame = options.parentWidget()
        assert frame is not None
        hover(frame)
        assert menu.panel is not None

        interactive.hide_options()

        assert menu.panel is None

    def test_closing_the_options_keeps_another_panels_menu(
        self, interactive: Overlay, panel: OverlayPanel, menu: _PanelMenu
    ) -> None:
        interactive.show_options(QLabel("options"))
        hover(panel.frame)

        interactive.hide_options()

        assert menu.panel is panel


class TestOptionsPanel:
    @pytest.fixture
    def interactive(self, overlay: Overlay) -> Overlay:
        overlay.show()
        overlay.mode = OverlayMode.INTERACTIVE
        return overlay

    def test_starts_hidden(self, overlay: Overlay) -> None:
        assert not overlay.options_visible

    def test_shows_widget_on_the_overlay(self, interactive: Overlay) -> None:
        options = QLabel("options")

        interactive.show_options(options)

        assert interactive.options_visible
        assert options.isVisible()
        assert options.window() is interactive.window

    def test_showing_again_keeps_the_widget(self, interactive: Overlay) -> None:
        options = QLabel("options")
        interactive.show_options(options)
        interactive.hide_options()

        interactive.show_options(options)

        assert options.isVisible()

    def test_new_widget_replaces_the_previous_one(
        self, interactive: Overlay, qtbot: QtBot
    ) -> None:
        old, new = QLabel("old"), QLabel("new")
        interactive.show_options(old)

        with qtbot.waitSignal(old.destroyed):
            interactive.show_options(new)

        assert new.isVisible()

    def test_hide_closes_the_panel(self, interactive: Overlay) -> None:
        interactive.show_options(QLabel("options"))

        interactive.hide_options()

        assert not interactive.options_visible

    def test_passive_mode_hides_the_panel(self, interactive: Overlay) -> None:
        interactive.show_options(QLabel("options"))

        interactive.mode = OverlayMode.PASSIVE

        assert not interactive.options_visible

    def test_interactive_mode_shows_the_panel_again(self, interactive: Overlay) -> None:
        interactive.show_options(QLabel("options"))
        interactive.mode = OverlayMode.PASSIVE

        interactive.mode = OverlayMode.INTERACTIVE

        assert interactive.options_visible

    def test_closed_panel_stays_closed_in_interactive_mode(
        self, interactive: Overlay
    ) -> None:
        interactive.show_options(QLabel("options"))
        interactive.hide_options()
        interactive.mode = OverlayMode.PASSIVE

        interactive.mode = OverlayMode.INTERACTIVE

        assert not interactive.options_visible

    def test_options_have_an_opaque_background(self, interactive: Overlay) -> None:
        interactive.interactive_background_opacity = 0.2
        options = QLabel("options")

        interactive.show_options(options)

        frame = options.parentWidget()
        while frame is not None and frame.objectName() != "panel":
            frame = frame.parentWidget()
        assert frame is not None
        opaque = theme.translucent(theme.current().background, 255)
        assert opaque in frame.styleSheet()


class TestOnDemandPanels:
    @pytest.fixture
    def interactive(self, overlay: Overlay, qtbot: QtBot) -> Overlay:
        overlay.show()
        overlay.mode = OverlayMode.INTERACTIVE
        qtbot.waitExposed(overlay.window)
        return overlay

    @pytest.fixture
    def editor(self, interactive: Overlay) -> OverlayPanel:
        return interactive.add_panel("Editor", on_demand=True)

    def test_starts_closed(self, editor: OverlayPanel, interactive: Overlay) -> None:
        assert not interactive.is_open(editor)
        assert editor.frame.isHidden()

    def test_open_shows_it_and_close_hides_it(
        self, editor: OverlayPanel, interactive: Overlay
    ) -> None:
        interactive.open_panel(editor)
        assert interactive.is_open(editor)
        assert editor.frame.isVisible()

        interactive.close_panel(editor)
        assert not interactive.is_open(editor)
        assert editor.frame.isHidden()

    def test_is_as_wide_as_its_content(
        self, editor: OverlayPanel, interactive: Overlay, qtbot: QtBot
    ) -> None:
        editor.add_widget(QLineEdit())  # Grows into all space it is given.

        interactive.open_panel(editor)

        qtbot.waitUntil(lambda: editor.frame.width() == editor.frame.sizeHint().width())

    def test_passive_mode_hides_it(
        self, editor: OverlayPanel, interactive: Overlay
    ) -> None:
        interactive.open_panel(editor)

        interactive.mode = OverlayMode.PASSIVE

        assert interactive.is_open(editor)
        assert editor.frame.isHidden()

    def test_interactive_mode_shows_it_again(
        self, editor: OverlayPanel, interactive: Overlay
    ) -> None:
        interactive.open_panel(editor)
        interactive.mode = OverlayMode.PASSIVE

        interactive.mode = OverlayMode.INTERACTIVE

        assert editor.frame.isVisible()

    def test_closed_panel_stays_closed_in_interactive_mode(
        self, editor: OverlayPanel, interactive: Overlay
    ) -> None:
        interactive.open_panel(editor)
        interactive.close_panel(editor)
        interactive.mode = OverlayMode.PASSIVE

        interactive.mode = OverlayMode.INTERACTIVE

        assert editor.frame.isHidden()

    def test_opened_in_passive_mode_shows_in_interactive_mode(
        self, editor: OverlayPanel, interactive: Overlay
    ) -> None:
        interactive.mode = OverlayMode.PASSIVE

        interactive.open_panel(editor)
        assert editor.frame.isHidden()

        interactive.mode = OverlayMode.INTERACTIVE
        assert editor.frame.isVisible()

    def test_cannot_be_hidden_by_the_user(
        self, editor: OverlayPanel, interactive: Overlay, qtbot: QtBot
    ) -> None:
        menu = interactive.window.findChild(_PanelMenu)
        assert menu is not None
        interactive.open_panel(editor)
        qtbot.wait(10)

        hover(editor.frame)

        assert menu.panel is editor
        assert menu.hide_button.isHidden()

    def test_closing_closes_its_menu(
        self, editor: OverlayPanel, interactive: Overlay, qtbot: QtBot
    ) -> None:
        menu = interactive.window.findChild(_PanelMenu)
        assert menu is not None
        interactive.open_panel(editor)
        qtbot.wait(10)
        hover(editor.frame)

        interactive.close_panel(editor)

        assert menu.panel is None

    def test_removed_panel_is_no_longer_open(
        self, editor: OverlayPanel, interactive: Overlay
    ) -> None:
        interactive.open_panel(editor)

        interactive.remove_panel(editor)

        assert not interactive.is_open(editor)

    def test_reset_returns_it_to_its_place(
        self, interactive: Overlay, qtbot: QtBot
    ) -> None:
        interactive.add_panel("Area")
        first = interactive.add_panel("First", on_demand=True)
        second = interactive.add_panel("Second", on_demand=True)
        interactive.open_panel(first)
        interactive.open_panel(second)
        qtbot.wait(10)
        default = second.frame.geometry()
        drag(qtbot, second.frame, QPoint(-200, 100))

        interactive.reset_panel_position(second)
        qtbot.wait(10)

        assert second.frame.geometry() == default


def resize_with(qtbot: QtBot, menu: _PanelMenu, offset: QPoint) -> None:
    """Drag the menu's resize grip by ``offset``."""
    grip = menu.resize_grip
    start = QPoint(5, 5)
    qtbot.mousePress(grip, Qt.MouseButton.LeftButton, pos=start)
    qtbot.mouseMove(grip, start + offset)
    qtbot.mouseRelease(grip, Qt.MouseButton.LeftButton, pos=start + offset)


class TestResizing:
    @pytest.fixture
    def interactive(self, overlay: Overlay, qtbot: QtBot) -> Overlay:
        overlay.show()
        overlay.mode = OverlayMode.INTERACTIVE
        qtbot.waitExposed(overlay.window)
        return overlay

    @pytest.fixture
    def menu(self, overlay: Overlay) -> _PanelMenu:
        menu = overlay.window.findChild(_PanelMenu)
        assert menu is not None
        return menu

    @pytest.fixture
    def panel(self, interactive: Overlay, qtbot: QtBot) -> OverlayPanel:
        panel = interactive.add_panel("Area")
        panel.add_label("Clearfell")
        qtbot.wait(10)
        return panel

    def test_grip_is_at_the_panels_bottom(
        self, panel: OverlayPanel, menu: _PanelMenu, qtbot: QtBot
    ) -> None:
        tall = QWidget()
        tall.setFixedHeight(300)
        panel.add_widget(tall)
        qtbot.wait(10)

        hover(panel.frame)

        grip = menu.resize_grip.geometry().translated(menu.pos())
        assert grip.bottom() == panel.frame.geometry().bottom()
        assert grip.y() > menu.reset_button.geometry().translated(menu.pos()).y()

    def test_dragging_the_grip_resizes_the_panel(
        self,
        interactive: Overlay,
        panel: OverlayPanel,
        menu: _PanelMenu,
        qtbot: QtBot,
    ) -> None:
        reports: list[Mapping[str, Size]] = []
        interactive.on_panels_resized(reports.append)
        before = panel.frame.size()
        hover(panel.frame)

        resize_with(qtbot, menu, QPoint(120, 80))
        qtbot.wait(10)

        expected = QSize(before.width() + 120, before.height() + 80)
        assert panel.frame.size() == expected
        assert interactive.is_resized(panel)
        assert reports == [{"Area": (expected.width(), expected.height())}]
        grip = menu.resize_grip.geometry().translated(menu.pos())
        assert grip.bottom() == panel.frame.geometry().bottom()

    def test_panel_cant_get_smaller_than_its_content(
        self, panel: OverlayPanel, menu: _PanelMenu, qtbot: QtBot
    ) -> None:
        hover(panel.frame)

        resize_with(qtbot, menu, QPoint(-5000, -5000))
        qtbot.wait(10)

        assert panel.frame.size() == panel.minimum_size

    def test_panel_stays_on_the_overlay(
        self,
        interactive: Overlay,
        panel: OverlayPanel,
        menu: _PanelMenu,
        qtbot: QtBot,
    ) -> None:
        hover(panel.frame)

        resize_with(qtbot, menu, QPoint(100_000, 100_000))
        qtbot.wait(10)

        assert panel.frame.geometry().right() < interactive.window.width()
        assert panel.frame.geometry().bottom() < interactive.window.height()

    def test_moved_panel_keeps_its_size(
        self, panel: OverlayPanel, menu: _PanelMenu, qtbot: QtBot
    ) -> None:
        hover(panel.frame)
        resize_with(qtbot, menu, QPoint(120, 80))
        qtbot.wait(10)
        size = panel.frame.size()

        drag(qtbot, panel.frame, QPoint(200, 100))
        qtbot.wait(10)

        assert panel.frame.size() == size

    def test_reset_restores_position_and_size(
        self,
        interactive: Overlay,
        panel: OverlayPanel,
        menu: _PanelMenu,
        qtbot: QtBot,
    ) -> None:
        default = panel.frame.size()
        hover(panel.frame)
        resize_with(qtbot, menu, QPoint(120, 80))
        reports: list[Mapping[str, Size]] = []
        interactive.on_panels_resized(reports.append)
        hover(panel.frame)
        assert menu.reset_button.isEnabled()

        menu.reset_button.click()
        qtbot.waitUntil(lambda: panel.frame.size() == default)

        assert not interactive.is_resized(panel)
        assert reports == [{}]

    def test_reset_all_restores_sizes(
        self,
        interactive: Overlay,
        panel: OverlayPanel,
        menu: _PanelMenu,
        qtbot: QtBot,
    ) -> None:
        default = panel.frame.size()
        hover(panel.frame)
        resize_with(qtbot, menu, QPoint(120, 80))

        interactive.reset_panel_positions()

        qtbot.waitUntil(lambda: panel.frame.size() == default)
        assert interactive.panel_sizes == {}

    def test_restores_sizes_also_of_later_panels(
        self, interactive: Overlay, panel: OverlayPanel, qtbot: QtBot
    ) -> None:
        interactive.restore_panel_sizes({"Area": (400, 300), "Later": (350, 250)})
        later = interactive.add_panel("Later")
        qtbot.wait(10)

        assert panel.frame.size() == QSize(400, 300)
        assert later.frame.size() == QSize(350, 250)

    def test_restored_size_too_small_for_the_content_grows(
        self, interactive: Overlay, panel: OverlayPanel, qtbot: QtBot
    ) -> None:
        interactive.restore_panel_sizes({"Area": (1, 1)})
        qtbot.wait(10)

        assert panel.frame.size() == panel.minimum_size

    def test_restored_size_too_large_for_the_screen_fits_on_it(
        self, interactive: Overlay, panel: OverlayPanel, qtbot: QtBot
    ) -> None:
        interactive.restore_panel_positions({"Area": (300, 200)})

        interactive.restore_panel_sizes({"Area": (100_000, 100_000)})
        qtbot.wait(10)

        assert panel.frame.geometry() == interactive.window.rect()
        # For a larger screen, e.g. once poetk is on a larger one again.
        assert interactive.panel_sizes == {"Area": (100_000, 100_000)}

    def test_other_buttons_dont_resize(
        self, panel: OverlayPanel, menu: _PanelMenu, qtbot: QtBot
    ) -> None:
        before = panel.frame.size()
        hover(panel.frame)
        grip = menu.resize_grip

        qtbot.mousePress(grip, Qt.MouseButton.RightButton, pos=QPoint(5, 5))
        qtbot.mouseMove(grip, QPoint(200, 200))
        qtbot.mouseRelease(grip, Qt.MouseButton.RightButton, pos=QPoint(200, 200))

        assert not grip.dragging
        assert panel.frame.size() == before

    def test_menu_stays_while_resizing(
        self, panel: OverlayPanel, menu: _PanelMenu, qtbot: QtBot
    ) -> None:
        hover(panel.frame)
        grip = menu.resize_grip
        qtbot.mousePress(grip, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))
        assert grip.dragging

        unhover(panel.frame)
        unhover(menu)
        qtbot.wait(400)  # Longer than the menu waits before it hides.

        assert menu.panel is panel
        qtbot.mouseRelease(grip, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))

    def test_resized_panel_keeps_its_widgets_together_at_the_top(
        self, interactive: Overlay, panel: OverlayPanel, qtbot: QtBot
    ) -> None:
        first = panel.widgets[0]
        second = panel.add_label("Act 1")
        layout = panel.frame.layout()
        assert layout is not None
        natural_top = first.y()

        interactive.restore_panel_sizes({"Area": (300, 400)})

        below_first = first.geometry().bottom() + 1 + layout.spacing()
        qtbot.waitUntil(lambda: panel.frame.height() == 400)
        qtbot.waitUntil(lambda: second.isVisible() and second.y() == below_first)
        assert first.y() == natural_top

    @pytest.mark.parametrize("nested", [False, True])
    def test_widgets_that_grow_fill_a_resized_panel(
        self, interactive: Overlay, panel: OverlayPanel, qtbot: QtBot, nested: bool
    ) -> None:
        text = QPlainTextEdit()
        if nested:
            box = QWidget()
            box_layout = QVBoxLayout(box)
            box_layout.setContentsMargins(0, 0, 0, 0)
            box_layout.addWidget(text)
            panel.add_widget(box)
        else:
            panel.add_widget(text)
        layout = panel.frame.layout()
        assert layout is not None

        interactive.restore_panel_sizes({"Area": (300, 400)})

        def text_bottom() -> int:
            return text.mapTo(panel.frame, QPoint(0, text.height() - 1)).y()

        qtbot.waitUntil(lambda: text_bottom() == layout.contentsRect().bottom())

    def test_resized_panel_grows_when_its_content_needs_more(
        self, interactive: Overlay, panel: OverlayPanel, qtbot: QtBot
    ) -> None:
        extra = QWidget()  # Shown in interactive mode only.
        extra.setFixedSize(400, 300)
        panel.add_widget(extra)
        interactive.on_mode_changed(
            lambda mode: extra.setVisible(mode is OverlayMode.INTERACTIVE)
        )
        interactive.mode = OverlayMode.PASSIVE
        interactive.restore_panel_sizes({"Area": (200, 100)})
        assert panel.frame.width() < 400

        interactive.mode = OverlayMode.INTERACTIVE

        qtbot.waitUntil(lambda: panel.frame.width() >= 400)

    def test_resized_panel_gives_back_the_width_of_interactive_only_widgets(
        self, interactive: Overlay, panel: OverlayPanel, qtbot: QtBot
    ) -> None:
        columns = QWidget()
        layout = QHBoxLayout(columns)
        layout.setSpacing(6)
        side = QWidget()
        side.setFixedSize(150, 50)
        layout.addWidget(side)
        layout.addWidget(QLabel("Note"), stretch=1)
        panel.add_widget(columns)
        panel.set_interactive_only(side)
        interactive.restore_panel_sizes({"Area": (500, 300)})

        interactive.mode = OverlayMode.PASSIVE

        qtbot.waitUntil(lambda: panel.frame.size() == QSize(500 - 150 - 6, 300))

    def test_resized_panel_gives_back_the_height_of_interactive_only_widgets(
        self, interactive: Overlay, panel: OverlayPanel, qtbot: QtBot
    ) -> None:
        panel.add_widget(QLabel("Steps"))
        below = QWidget()
        below.setFixedSize(50, 80)
        panel.add_widget(below)
        panel.set_interactive_only(below)
        interactive.restore_panel_sizes({"Area": (500, 300)})
        layout = panel.frame.layout()
        assert layout is not None
        spacing = layout.spacing()

        interactive.mode = OverlayMode.PASSIVE

        qtbot.waitUntil(lambda: panel.frame.size() == QSize(500, 300 - 80 - spacing))
        interactive.mode = OverlayMode.INTERACTIVE
        qtbot.waitUntil(lambda: panel.frame.size() == QSize(500, 300))


@pytest.mark.parametrize("mode", list(OverlayMode))
def test_interactive_only_widgets_show_in_interactive_mode(
    overlay: Overlay, mode: OverlayMode
) -> None:
    panel = overlay.add_panel("Area")
    controls = QPushButton("Start")
    panel.add_widget(controls)
    overlay.mode = mode

    panel.set_interactive_only(controls)

    assert controls.isVisibleTo(panel.frame) is (mode is OverlayMode.INTERACTIVE)
    overlay.toggle_mode()
    assert controls.isVisibleTo(panel.frame) is (mode is OverlayMode.PASSIVE)


def test_closed_radial_menus_are_reported(overlay: Overlay) -> None:
    closed: list[None] = []
    stop = overlay.on_menu_closed(lambda: closed.append(None))
    chosen: list[RadialItem] = []
    menu = overlay.add_radial_menu([RadialItem("Town")], chosen.append)

    menu.open((400, 400))
    menu.close()
    stop()
    menu.open((400, 400))
    menu.close()
    overlay.remove_radial_menu(menu)

    assert closed == [None]
    assert chosen == []


class TestTitleButtons:
    def test_minimize_shows_in_interactive_mode_only(self, overlay: Overlay) -> None:
        panel = overlay.add_panel("Area")
        assert panel.minimize_button.isHidden()

        overlay.mode = OverlayMode.INTERACTIVE

        assert not panel.minimize_button.isHidden()
        assert panel.close_button.isHidden()

    def test_close_shows_with_a_handler_and_calls_it(self, overlay: Overlay) -> None:
        panel = overlay.add_panel("Area")
        closes: list[None] = []
        panel.close_handler = lambda: closes.append(None)
        overlay.mode = OverlayMode.INTERACTIVE

        panel.close_button.click()

        assert closes == [None]
        panel.close_handler = None
        assert panel.close_button.isHidden()

    def test_panel_keeps_its_size_between_modes(self, overlay: Overlay) -> None:
        panel = overlay.add_panel("Area")
        panel.close_handler = lambda: None
        passive = panel.frame.sizeHint()

        overlay.mode = OverlayMode.INTERACTIVE

        assert panel.frame.sizeHint() == passive

    def test_options_close_but_dont_minimize(
        self, overlay: Overlay, qtbot: QtBot
    ) -> None:
        overlay.show()
        overlay.mode = OverlayMode.INTERACTIVE
        options = QLabel("Options")
        overlay.show_options(options)
        frame = options.parentWidget()
        assert frame is not None
        buttons = {
            button.toolTip(): button
            for button in frame.findChildren(QPushButton)
            if button.isVisibleTo(frame)
        }
        assert set(buttons) == {"Close"}

        buttons["Close"].click()

        assert not overlay.options_visible

    @pytest.mark.parametrize(
        ("title", "initials"),
        [
            ("Notes editor", "NE"),
            ("Notes (Act 1)", "NA"),
            ("Clipboard", "C"),
            ("speedrun_timer", "ST"),
        ],
    )
    def test_initials_name_the_panel(
        self, overlay: Overlay, title: str, initials: str
    ) -> None:
        assert overlay.add_panel(title).initials == initials


class TestMinimizing:
    @pytest.fixture
    def interactive(self, overlay: Overlay) -> Overlay:
        overlay.mode = OverlayMode.INTERACTIVE
        return overlay

    @pytest.fixture
    def panel(self, interactive: Overlay) -> OverlayPanel:
        return interactive.add_panel("Notes editor", "notes.editor")

    def test_minimize_hides_the_panel_and_offers_a_button(
        self, interactive: Overlay, panel: OverlayPanel
    ) -> None:
        panel.minimize_button.click()

        assert panel.frame.isHidden()
        [button] = interactive.dock_buttons
        assert button.text() == "NE"
        assert button.toolTip() == "Show Notes editor"
        assert interactive.minimized_panels == {"notes.editor"}

    def test_the_button_shows_the_panel_again(
        self, interactive: Overlay, panel: OverlayPanel
    ) -> None:
        interactive.set_minimized(panel, True)

        interactive.dock_buttons[0].click()

        assert not panel.frame.isHidden()
        assert interactive.dock_buttons == []
        assert not interactive.is_minimized(panel)

    def test_minimized_panel_stays_hidden_in_passive_mode(
        self, interactive: Overlay, panel: OverlayPanel
    ) -> None:
        interactive.set_minimized(panel, True)
        dock = interactive.dock_buttons[0].parentWidget()
        assert dock is not None

        interactive.mode = OverlayMode.PASSIVE

        assert panel.frame.isHidden()
        assert dock.isHidden()

    def test_button_shows_the_panel_icon(
        self, interactive: Overlay, panel: OverlayPanel
    ) -> None:
        interactive.set_minimized(panel, True)

        panel.icon = _ICONS / "gear.svg"

        [button] = interactive.dock_buttons
        assert button.text() == ""
        assert not button.icon().isNull()

    def test_button_follows_the_title(
        self, interactive: Overlay, panel: OverlayPanel
    ) -> None:
        interactive.set_minimized(panel, True)

        panel.title = "Route editor"

        assert interactive.dock_buttons[0].text() == "RE"

    def test_minimizing_is_reported(
        self, interactive: Overlay, panel: OverlayPanel
    ) -> None:
        reports: list[Set[str]] = []
        stop = interactive.on_panels_minimized(reports.append)

        interactive.set_minimized(panel, True)
        stop()
        interactive.set_minimized(panel, False)

        assert reports == [{"notes.editor"}]

    def test_restored_minimized_panels_apply_to_later_panels(
        self, interactive: Overlay, panel: OverlayPanel
    ) -> None:
        interactive.restore_minimized_panels(["notes.editor", "notes.note-1"])
        later = interactive.add_panel("Notes", "notes.note-1")

        assert panel.frame.isHidden()
        assert later.frame.isHidden()
        assert len(interactive.dock_buttons) == 2

    def test_on_demand_panel_offers_a_button_only_while_open(
        self, interactive: Overlay
    ) -> None:
        editor = interactive.add_panel("Editor", on_demand=True)
        interactive.open_panel(editor)
        interactive.set_minimized(editor, True)
        assert len(interactive.dock_buttons) == 1

        interactive.close_panel(editor)
        assert interactive.dock_buttons == []

    def test_opening_a_minimized_panel_shows_it_again(
        self, interactive: Overlay
    ) -> None:
        editor = interactive.add_panel("Editor", on_demand=True)
        interactive.set_minimized(editor, True)
        reports: list[Set[str]] = []
        interactive.on_panels_minimized(reports.append)

        interactive.open_panel(editor)

        assert not editor.frame.isHidden()
        assert interactive.dock_buttons == []
        assert reports == [set()]

    def test_opening_can_keep_a_panel_minimized(self, interactive: Overlay) -> None:
        editor = interactive.add_panel("Editor", on_demand=True)
        interactive.set_minimized(editor, True)

        interactive.open_panel(editor, keep_minimized=True)

        assert interactive.is_open(editor)
        assert editor.frame.isHidden()
        assert len(interactive.dock_buttons) == 1

    def test_removed_panel_takes_its_button_along(
        self, interactive: Overlay, panel: OverlayPanel
    ) -> None:
        interactive.set_minimized(panel, True)

        interactive.remove_panel(panel)

        assert interactive.dock_buttons == []

    def test_minimizing_closes_the_panel_menu(
        self, interactive: Overlay, panel: OverlayPanel, qtbot: QtBot
    ) -> None:
        interactive.show()
        qtbot.waitExposed(interactive.window)
        menu = interactive.window.findChild(_PanelMenu)
        assert menu is not None
        hover(panel.frame)
        assert menu.panel is panel

        interactive.set_minimized(panel, True)

        assert menu.panel is None


class TestLayers:
    def test_layer_covers_the_overlay_below_the_panels(self, overlay: Overlay) -> None:
        panel = overlay.add_panel("Area")
        layer = QWidget()

        overlay.add_layer(layer)
        overlay.show()

        assert overlay.layers == [layer]
        assert layer.geometry() == overlay.window.rect()
        assert not layer.isHidden()
        siblings = overlay.window.children()
        assert siblings.index(layer) < siblings.index(panel.frame)

    def test_clicks_go_through_the_layer(self, overlay: Overlay, qtbot: QtBot) -> None:
        overlay.show()
        overlay.add_layer(QWidget())
        overlay.mode = OverlayMode.INTERACTIVE
        qtbot.waitExposed(overlay.window)
        center = overlay.window.rect().center()

        qtbot.mouseClick(overlay.window, Qt.MouseButton.LeftButton, pos=center)

        assert overlay.mode is OverlayMode.PASSIVE

    def test_removed_layer_is_gone(self, overlay: Overlay) -> None:
        layer = QWidget()
        overlay.add_layer(layer)

        overlay.remove_layer(layer)

        assert overlay.layers == []


class TestCover:
    def test_covers_the_overlay_above_the_panels_in_interactive_mode(
        self, overlay: Overlay
    ) -> None:
        panel = overlay.add_panel("Area")
        cover = QWidget()

        overlay.cover = cover
        overlay.show()

        assert overlay.cover is cover
        assert cover.isHidden()
        overlay.mode = OverlayMode.INTERACTIVE
        assert not cover.isHidden()
        assert cover.geometry() == overlay.window.rect()
        siblings = overlay.window.children()
        assert siblings.index(cover) > siblings.index(panel.frame)

    def test_shows_each_time_the_overlay_becomes_interactive(
        self, overlay: Overlay
    ) -> None:
        cover = QWidget()
        overlay.cover = cover

        for _ in range(2):
            overlay.mode = OverlayMode.INTERACTIVE
            assert not cover.isHidden()
            overlay.mode = OverlayMode.PASSIVE
            assert cover.isHidden()

    def test_clicks_on_the_cover_stay_in_interactive_mode(
        self, overlay: Overlay, qtbot: QtBot
    ) -> None:
        overlay.show()
        overlay.cover = QWidget()
        overlay.mode = OverlayMode.INTERACTIVE
        qtbot.waitExposed(overlay.window)
        center = overlay.window.rect().center()

        qtbot.mouseClick(overlay.window, Qt.MouseButton.LeftButton, pos=center)

        assert overlay.mode is OverlayMode.INTERACTIVE

    def test_a_new_cover_deletes_the_one_before(
        self, overlay: Overlay, qtbot: QtBot
    ) -> None:
        first = QWidget()
        overlay.cover = first

        with qtbot.waitSignal(first.destroyed):
            overlay.cover = None

        assert overlay.cover is None


class TestTemporaryPanels:
    @pytest.fixture
    def shown(self, overlay: Overlay, qtbot: QtBot) -> Overlay:
        overlay.show()
        qtbot.waitExposed(overlay.window)
        return overlay

    @pytest.fixture
    def check(self, shown: Overlay) -> OverlayPanel:
        return shown.add_panel("Check", temporary=True)

    def left(self, overlay: Overlay) -> Position:
        return (10, overlay.window.height() // 2)

    def right(self, overlay: Overlay) -> Position:
        return (overlay.window.width() - 10, overlay.window.height() // 2)

    def test_starts_closed(self, check: OverlayPanel, shown: Overlay) -> None:
        assert not shown.is_open(check)
        assert check.frame.isHidden()

    def test_opening_makes_the_overlay_interactive_with_only_this_panel(
        self, check: OverlayPanel, shown: Overlay
    ) -> None:
        other = shown.add_panel("Area")

        shown.open_panel(check, self.left(shown))

        assert shown.mode is OverlayMode.INTERACTIVE
        assert shown.is_open(check)
        assert check.frame.isVisible()
        assert other.frame.isHidden()
        assert not options_button(shown).isVisible()
        assert not shown.window.dimmed

    def test_passive_mode_closes_it_and_shows_the_others(
        self, check: OverlayPanel, shown: Overlay
    ) -> None:
        other = shown.add_panel("Area")
        shown.open_panel(check, self.left(shown))

        shown.mode = OverlayMode.PASSIVE

        assert not shown.is_open(check)
        assert check.frame.isHidden()
        assert other.frame.isVisible()

    def test_closes_on_a_click_next_to_it(
        self, check: OverlayPanel, shown: Overlay, qtbot: QtBot
    ) -> None:
        shown.open_panel(check, self.left(shown))

        qtbot.mouseClick(shown.window, Qt.MouseButton.LeftButton, pos=QPoint(5, 5))

        assert not shown.is_open(check)
        assert shown.mode is OverlayMode.PASSIVE

    def test_stays_closed_in_interactive_mode(
        self, check: OverlayPanel, shown: Overlay
    ) -> None:
        shown.open_panel(check, self.left(shown))
        shown.mode = OverlayMode.PASSIVE

        shown.mode = OverlayMode.INTERACTIVE

        assert check.frame.isHidden()
        assert shown.window.dimmed

    def test_close_makes_the_overlay_passive(
        self, check: OverlayPanel, shown: Overlay
    ) -> None:
        shown.open_panel(check, self.left(shown))

        shown.close_panel(check)

        assert not shown.is_open(check)
        assert shown.mode is OverlayMode.PASSIVE

    def test_closing_a_closed_one_keeps_the_mode(
        self, check: OverlayPanel, shown: Overlay
    ) -> None:
        shown.mode = OverlayMode.INTERACTIVE

        shown.close_panel(check)

        assert shown.mode is OverlayMode.INTERACTIVE

    def test_doesnt_open_while_the_game_has_no_focus(
        self, check: OverlayPanel, shown: Overlay
    ) -> None:
        shown.game_focused = False

        shown.open_panel(check, self.left(shown))

        assert not shown.is_open(check)

    def test_opens_at_the_mouse_by_default(
        self, check: OverlayPanel, shown: Overlay
    ) -> None:
        shown.open_panel(check)

        assert shown.is_open(check)

    def test_another_one_replaces_it(self, check: OverlayPanel, shown: Overlay) -> None:
        other = shown.add_panel("Other check", temporary=True)
        shown.open_panel(check, self.left(shown))

        shown.open_panel(other, self.left(shown))

        assert not shown.is_open(check)
        assert check.frame.isHidden()
        assert other.frame.isVisible()

    def test_is_as_tall_as_the_screen(
        self, check: OverlayPanel, shown: Overlay
    ) -> None:
        shown.open_panel(check, self.left(shown))

        width = min(460, shown.window.width())
        assert check.frame.size() == QSize(width, shown.window.height())
        assert check.frame.y() == 0

    def game_panel(self, overlay: Overlay) -> int:
        """How wide the game's inventory and stash are."""
        return round(overlay.window.height() * 986 / 1600)

    def test_opens_next_to_the_stash_on_the_left(
        self, check: OverlayPanel, shown: Overlay
    ) -> None:
        shown.restore_panel_sizes({"Check": (200, 300)})  # Fits beside the stash.

        shown.open_panel(check, self.left(shown))

        assert check.frame.x() == self.game_panel(shown)

    def test_opens_next_to_the_inventory_on_the_right(
        self, check: OverlayPanel, shown: Overlay
    ) -> None:
        shown.restore_panel_sizes({"Check": (200, 300)})

        shown.open_panel(check, self.right(shown))

        right = shown.window.width() - self.game_panel(shown)
        assert check.frame.geometry().right() + 1 == right

    def test_resize_lasts_only_until_poetk_quits(
        self, check: OverlayPanel, shown: Overlay, qtbot: QtBot
    ) -> None:
        sizes: list[Mapping[str, Size]] = []
        shown.on_panels_resized(sizes.append)
        shown.open_panel(check, self.left(shown))
        menu = shown.window.findChild(_PanelMenu)
        assert menu is not None
        hover(check.frame)

        width = check.frame.width()

        resize_with(qtbot, menu, QPoint(-100, -100))
        shown.mode = OverlayMode.PASSIVE
        shown.open_panel(check, self.left(shown))

        assert check.frame.width() == width - 100
        assert shown.panel_sizes == {}
        assert sizes == [{}]

    def test_menu_offers_only_options_and_resizing(
        self, check: OverlayPanel, shown: Overlay
    ) -> None:
        shown.panel_options = lambda panel: lambda: None
        shown.open_panel(check, self.left(shown))
        menu = shown.window.findChild(_PanelMenu)
        assert menu is not None

        hover(check.frame)

        assert menu.panel is check
        assert menu.options_button.isVisible()
        assert menu.resize_grip.isVisible()
        assert menu.hide_button.isHidden()
        assert menu.reset_button.isHidden()
        assert check.minimize_button.isHidden()
        assert not shown.can_hide(check)

    def test_cant_be_moved(
        self, check: OverlayPanel, shown: Overlay, qtbot: QtBot
    ) -> None:
        shown.open_panel(check, self.left(shown))
        place = check.frame.pos()

        drag(qtbot, check.frame, QPoint(-200, 100))

        assert check.frame.pos() == place
        assert shown.panel_positions == {}

    def test_options_close_it_but_stay_interactive(
        self, check: OverlayPanel, shown: Overlay
    ) -> None:
        other = shown.add_panel("Area")
        shown.open_panel(check, self.left(shown))

        shown.show_options(QLabel("Options"))

        assert not shown.is_open(check)
        assert shown.mode is OverlayMode.INTERACTIVE
        assert shown.options_visible
        assert other.frame.isVisible()

    def test_reset_keeps_it_in_its_place(
        self, check: OverlayPanel, shown: Overlay
    ) -> None:
        shown.open_panel(check, self.left(shown))
        place = check.frame.geometry()

        shown.reset_panel_positions()

        assert check.frame.geometry() == place
        assert check.frame.parentWidget() is shown.window

    def test_removing_the_open_one_makes_the_overlay_passive(
        self, check: OverlayPanel, shown: Overlay
    ) -> None:
        shown.open_panel(check, self.left(shown))

        shown.remove_panel(check)

        assert shown.mode is OverlayMode.PASSIVE

    def test_cant_be_on_demand_too(self, shown: Overlay) -> None:
        with pytest.raises(ValueError, match="both"):
            shown.add_panel("Check", on_demand=True, temporary=True)
