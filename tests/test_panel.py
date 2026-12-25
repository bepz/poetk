from pathlib import Path

import pytest
from PySide6.QtWidgets import QLabel

from poetk.overlay import Overlay, OverlayMode
from poetk.panel import Panel


@pytest.fixture
def panel(overlay: Overlay) -> Panel:
    return Panel(overlay.add_panel("Sample"), overlay)


@pytest.fixture
def on_demand(overlay: Overlay) -> Panel:
    return Panel(overlay.add_panel("Editor", on_demand=True), overlay)


def test_title_can_change(panel: Panel, overlay: Overlay) -> None:
    panel.title = "Sample (route)"

    assert panel.title == "Sample (route)"
    assert overlay.panels[0].title == "Sample (route)"


def test_widgets_are_added_and_cleared(panel: Panel) -> None:
    label = panel.add_label("Hello")
    other = QLabel("World")
    panel.add_widget(other)
    assert panel.widgets == [label, other]
    assert label.text() == "Hello"

    panel.clear()

    assert panel.widgets == []


def test_on_demand_panel_opens_and_closes(on_demand: Panel, overlay: Overlay) -> None:
    assert not on_demand.is_open

    on_demand.open()
    assert on_demand.is_open

    on_demand.close()
    assert not on_demand.is_open


def test_can_be_hidden_in_passive_mode(panel: Panel, overlay: Overlay) -> None:
    panel.hidden_when_passive = True
    assert panel.hidden_when_passive
    assert overlay.hidden_panels == {"Sample"}
    assert overlay.panels[0].frame.isHidden()

    overlay.mode = OverlayMode.INTERACTIVE
    panel.hidden_when_passive = False
    assert not panel.hidden_when_passive
    assert overlay.hidden_panels == set()


def test_close_handler_shows_a_close_button(panel: Panel, overlay: Overlay) -> None:
    closes: list[None] = []
    overlay.mode = OverlayMode.INTERACTIVE

    panel.close_handler = lambda: closes.append(None)
    overlay.panels[0].close_button.click()

    assert closes == [None]


def test_close_handler_can_be_removed(panel: Panel) -> None:
    def close() -> None:
        pass

    panel.close_handler = close
    assert panel.close_handler is close

    panel.close_handler = None
    assert panel.close_handler is None


def test_icon_shows_on_the_button_of_the_minimized_panel(
    panel: Panel, overlay: Overlay, tmp_path: Path
) -> None:
    icon = tmp_path / "icon.svg"
    icon.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8")

    panel.icon = icon

    assert overlay.panels[0].icon == icon
    assert panel.icon == icon


def test_can_show_only_in_interactive_mode(panel: Panel, overlay: Overlay) -> None:
    overlay.show()
    frame = overlay.panels[0].frame

    panel.interactive_only = True
    assert panel.interactive_only
    assert not frame.isVisible()

    overlay.mode = OverlayMode.INTERACTIVE
    assert frame.isVisible()
    assert not overlay.panels[0].faded
    assert overlay.hidden_panels == set()

    overlay.mode = OverlayMode.PASSIVE
    panel.interactive_only = False
    assert not panel.interactive_only
    assert frame.isVisible()


def test_removed_panel_is_no_longer_interactive_only(overlay: Overlay) -> None:
    frame = overlay.add_panel("Sample")
    Panel(frame, overlay).interactive_only = True

    overlay.remove_panel(frame)

    assert not overlay.is_interactive_only(frame)


def test_temporary_panel_opens_and_closes(overlay: Overlay) -> None:
    panel = Panel(overlay.add_panel("Check", temporary=True), overlay)

    panel.open(at=(10, 10))
    assert panel.is_open
    assert overlay.mode is OverlayMode.INTERACTIVE

    panel.close()
    assert not panel.is_open
    assert overlay.mode is OverlayMode.PASSIVE
