import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QPushButton
from pytestqt.qtbot import QtBot

from poetk.overlay import Overlay, OverlayMode


def options_button(overlay: Overlay) -> QPushButton:
    button = overlay.window.findChild(QPushButton)
    assert button is not None
    return button


def ignores_input(overlay: Overlay) -> bool:
    flags = overlay.window.windowFlags()
    return bool(flags & Qt.WindowType.WindowTransparentForInput)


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
