from poetk.overlay import Overlay, OverlayMode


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
