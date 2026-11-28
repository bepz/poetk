from collections.abc import Mapping

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtWidgets import QLabel, QPushButton, QWidget
from pytestqt.qtbot import QtBot

from poetk.overlay import Overlay, OverlayMode, OverlayPanel, Position


def options_button(overlay: Overlay) -> QPushButton:
    button = overlay.window.findChild(QPushButton)
    assert button is not None
    return button


def ignores_input(overlay: Overlay) -> bool:
    """Whether Qt lets input pass through the overlay window."""
    handle = overlay.window.windowHandle()
    flags = overlay.window.windowFlags() if handle is None else handle.flags()
    return bool(flags & Qt.WindowType.WindowTransparentForInput)


def background_alpha(overlay: Overlay) -> float:
    """How opaque the empty overlay background ends up on screen, of 255."""
    background = overlay.window.grab().toImage().pixelColor(QPoint(1, 1))
    return background.alpha() * overlay.window.windowOpacity()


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

        overlay.set_mode(OverlayMode.INTERACTIVE)

        assert modes == [OverlayMode.INTERACTIVE]

    def test_setting_the_current_mode_notifies_nobody(self, overlay: Overlay) -> None:
        modes: list[OverlayMode] = []
        overlay.on_mode_changed(modes.append)

        overlay.set_mode(OverlayMode.PASSIVE)

        assert modes == []

    def test_passive_mode_lets_input_through(self, overlay: Overlay) -> None:
        assert ignores_input(overlay)

    def test_interactive_mode_accepts_input(self, overlay: Overlay) -> None:
        overlay.show()

        overlay.set_mode(OverlayMode.INTERACTIVE)

        assert not ignores_input(overlay)
        assert overlay.window.isVisible()

    def test_passive_mode_lets_input_through_again(self, overlay: Overlay) -> None:
        overlay.show()
        overlay.set_mode(OverlayMode.INTERACTIVE)

        overlay.set_mode(OverlayMode.PASSIVE)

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

        overlay.set_mode(OverlayMode.INTERACTIVE)
        qtbot.wait(10)

        assert panel.frame.pos() == passive_position

    def test_removed_handler_is_not_called(self, overlay: Overlay) -> None:
        modes: list[OverlayMode] = []
        remove = overlay.on_mode_changed(modes.append)

        remove()
        overlay.toggle_mode()

        assert modes == []


class TestPanels:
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


class TestWindow:
    def test_show_covers_the_primary_screen(self, overlay: Overlay) -> None:
        overlay.show()

        screen = overlay.window.screen().geometry()
        assert overlay.window.geometry() == screen

    def test_opacity_applies_to_the_window(self, overlay: Overlay) -> None:
        overlay.set_opacity(0.5)

        # Qt stores opacity in steps of 1/255.
        assert overlay.window.windowOpacity() == pytest.approx(0.5, abs=0.01)

    @pytest.mark.parametrize("opacity", [0.1, 0.37, 1.0])
    def test_background_is_never_fully_transparent(
        self, overlay: Overlay, opacity: float
    ) -> None:
        # Windows lets clicks on fully transparent pixels fall through.
        overlay.set_opacity(opacity)

        assert background_alpha(overlay) >= 1

    @pytest.mark.parametrize("opacity", [0.5, 1.0])
    def test_interactive_mode_darkens_the_game(
        self, overlay: Overlay, opacity: float
    ) -> None:
        overlay.set_opacity(opacity)
        passive = background_alpha(overlay)

        overlay.set_mode(OverlayMode.INTERACTIVE)

        assert passive < 2
        assert background_alpha(overlay) == pytest.approx(110, abs=3)

    def test_passive_mode_stops_darkening(self, overlay: Overlay) -> None:
        overlay.set_mode(OverlayMode.INTERACTIVE)

        overlay.set_mode(OverlayMode.PASSIVE)

        assert background_alpha(overlay) < 2


class TestGameFocus:
    def test_hides_while_game_is_not_focused(self, overlay: Overlay) -> None:
        overlay.show()

        overlay.set_game_focused(False)
        assert not overlay.window.isVisible()

        overlay.set_game_focused(True)
        assert overlay.window.isVisible()

    def test_show_waits_for_game_focus(self, overlay: Overlay) -> None:
        overlay.set_game_focused(False)

        overlay.show()

        assert not overlay.window.isVisible()
        assert not overlay.game_focused

    def test_regained_focus_does_not_show_an_unshown_overlay(
        self, overlay: Overlay
    ) -> None:
        overlay.set_game_focused(False)

        overlay.set_game_focused(True)

        assert not overlay.window.isVisible()

    def test_losing_focus_returns_to_passive_mode(self, overlay: Overlay) -> None:
        overlay.show()
        overlay.set_mode(OverlayMode.INTERACTIVE)

        overlay.set_game_focused(False)

        assert overlay.mode is OverlayMode.PASSIVE

    def test_no_interactive_mode_without_focus(self, overlay: Overlay) -> None:
        overlay.show()
        overlay.set_game_focused(False)

        overlay.toggle_mode()

        assert overlay.mode is OverlayMode.PASSIVE


class TestBackgroundClick:
    @pytest.fixture
    def interactive(self, overlay: Overlay, qtbot: QtBot) -> Overlay:
        overlay.show()
        overlay.set_mode(OverlayMode.INTERACTIVE)
        qtbot.waitExposed(overlay.window)
        return overlay

    def test_returns_to_passive_mode(self, interactive: Overlay, qtbot: QtBot) -> None:
        center = interactive.window.rect().center()

        qtbot.mouseClick(interactive.window, Qt.MouseButton.LeftButton, pos=center)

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
        overlay.set_mode(OverlayMode.INTERACTIVE)
        assert button.isVisible()

    def test_click_requests_options(self, overlay: Overlay, qtbot: QtBot) -> None:
        requests: list[None] = []
        overlay.on_options_requested(lambda: requests.append(None))
        overlay.show()
        overlay.set_mode(OverlayMode.INTERACTIVE)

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
        overlay.set_mode(OverlayMode.INTERACTIVE)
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
        overlay.set_mode(OverlayMode.INTERACTIVE)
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


class TestOptionsPanel:
    @pytest.fixture
    def interactive(self, overlay: Overlay) -> Overlay:
        overlay.show()
        overlay.set_mode(OverlayMode.INTERACTIVE)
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

    def test_passive_mode_closes_the_panel(self, interactive: Overlay) -> None:
        interactive.show_options(QLabel("options"))

        interactive.set_mode(OverlayMode.PASSIVE)

        assert not interactive.options_visible

    def test_overlay_is_opaque_while_shown(self, interactive: Overlay) -> None:
        interactive.set_opacity(0.5)

        interactive.show_options(QLabel("options"))
        assert interactive.window.windowOpacity() == 1.0

        interactive.hide_options()
        assert interactive.window.windowOpacity() == pytest.approx(0.5, abs=0.01)
