from typing import Any

import pytest
from PySide6.QtWidgets import (
    QCheckBox,
    QDialogButtonBox,
    QDoubleSpinBox,
    QLabel,
    QLineEdit,
    QPushButton,
)
from pytestqt.qtbot import QtBot

from poetk import Tool
from poetk.app.options_panel import OptionsPanel
from poetk.app.tool_manager import ToolManager
from poetk.client_log import ClientLog
from poetk.config import (
    GLOBAL_SECTION,
    ConfigSection,
    ConfigStore,
    GlobalConfig,
    Resolution,
)
from poetk.overlay import Overlay


@pytest.fixture
def global_config(config_store: ConfigStore) -> ConfigSection[GlobalConfig]:
    return config_store.register(GLOBAL_SECTION, GlobalConfig)


@pytest.fixture
def tools(
    config_store: ConfigStore,
    client_log: ClientLog,
    overlay: Overlay,
    sample_tools: dict[str, type[Tool[Any]]],
) -> ToolManager:
    return ToolManager(config_store, client_log, overlay, sample_tools)


@pytest.fixture
def resolved() -> list[ConfigSection[Any]]:
    return []


@pytest.fixture
def panel(
    qtbot: QtBot,
    global_config: ConfigSection[GlobalConfig],
    tools: ToolManager,
    resolved: list[ConfigSection[Any]],
) -> OptionsPanel:
    panel = OptionsPanel(global_config, tools, resolved.append)
    qtbot.addWidget(panel)
    panel.refresh()
    return panel


def tab_titles(panel: OptionsPanel) -> list[str]:
    return [panel.tabs.tabText(index) for index in range(panel.tabs.count())]


def tab(panel: OptionsPanel, title: str) -> Any:
    return panel.tabs.widget(tab_titles(panel).index(title))


def test_has_general_tab_and_one_tab_per_tool(panel: OptionsPanel) -> None:
    assert tab_titles(panel) == ["General", "Counter"]


def test_general_options_are_saved(
    panel: OptionsPanel, global_config: ConfigSection[GlobalConfig]
) -> None:
    tab(panel, "General").findChild(QDoubleSpinBox).setValue(0.5)

    assert panel.apply()

    assert global_config.value.overlay_opacity == 0.5


def test_disabling_a_tool_is_saved(
    panel: OptionsPanel, global_config: ConfigSection[GlobalConfig]
) -> None:
    tab(panel, "Counter").findChild(QCheckBox).setChecked(False)

    panel.apply()

    assert global_config.value.enabled_tools == {"counter": False}


def test_tool_options_are_saved(panel: OptionsPanel, tools: ToolManager) -> None:
    tab(panel, "Counter").findChild(QLineEdit).setText("Deaths")

    panel.apply()

    assert tools.sections["counter"].value.label == "Deaths"


def test_unchanged_options_are_not_saved_again(
    panel: OptionsPanel, config_store: ConfigStore
) -> None:
    panel.apply()

    assert not config_store.path.exists()


def test_invalid_values_are_shown_and_nothing_is_saved(
    panel: OptionsPanel, global_config: ConfigSection[GlobalConfig]
) -> None:
    tab(panel, "General").findChild(QDoubleSpinBox).setValue(0.5)
    tab(panel, "Counter").findChild(QLineEdit).setText("")

    assert not panel.apply()

    assert "Counter > label: String should have at least 1 character" in (
        panel.error_label.text()
    )
    assert global_config.value.overlay_opacity == 0.9


@pytest.fixture
def closes(panel: OptionsPanel) -> list[None]:
    closes: list[None] = []
    panel.closed.connect(lambda: closes.append(None))
    return closes


def click(panel: OptionsPanel, button: QDialogButtonBox.StandardButton) -> None:
    buttons = panel.findChild(QDialogButtonBox)
    assert buttons is not None
    buttons.button(button).click()


def test_ok_saves_and_closes(
    panel: OptionsPanel, global_config: ConfigSection[GlobalConfig], closes: list[None]
) -> None:
    tab(panel, "General").findChild(QDoubleSpinBox).setValue(0.5)

    click(panel, QDialogButtonBox.StandardButton.Ok)

    assert closes == [None]
    assert global_config.value.overlay_opacity == 0.5


def test_ok_with_invalid_values_stays_open(
    panel: OptionsPanel, closes: list[None]
) -> None:
    tab(panel, "Counter").findChild(QLineEdit).setText("")

    click(panel, QDialogButtonBox.StandardButton.Ok)

    assert closes == []


def test_cancel_closes_without_saving(
    panel: OptionsPanel, config_store: ConfigStore, closes: list[None]
) -> None:
    tab(panel, "General").findChild(QDoubleSpinBox).setValue(0.5)

    click(panel, QDialogButtonBox.StandardButton.Cancel)

    assert closes == [None]
    assert not config_store.path.exists()


def test_reset_positions_button_requests_reset(
    panel: OptionsPanel, closes: list[None]
) -> None:
    requests: list[None] = []
    panel.reset_positions_requested.connect(lambda: requests.append(None))
    buttons = tab(panel, "General").findChildren(QPushButton)
    reset = next(b for b in buttons if b.text() == "Reset panel positions")

    reset.click()

    assert requests == [None]
    assert closes == []


class ToolWithoutOptions(Tool):
    name = "Without options"

    def start(self) -> None:
        pass


def test_tool_without_options_has_only_the_enabled_switch(
    qtbot: QtBot,
    config_store: ConfigStore,
    global_config: ConfigSection[GlobalConfig],
    client_log: ClientLog,
    overlay: Overlay,
) -> None:
    tools = ToolManager(
        config_store, client_log, overlay, {"plain": ToolWithoutOptions}
    )
    panel = OptionsPanel(global_config, tools, lambda section: None)
    qtbot.addWidget(panel)
    panel.refresh()

    texts = [
        label.text() for label in tab(panel, "Without options").findChildren(QLabel)
    ]

    assert tab(panel, "Without options").findChild(QCheckBox) is not None
    assert "This tool has no options." in texts
    assert panel.apply()


def test_apply_before_refresh_saves_nothing(
    qtbot: QtBot,
    global_config: ConfigSection[GlobalConfig],
    tools: ToolManager,
    config_store: ConfigStore,
) -> None:
    panel = OptionsPanel(global_config, tools, lambda _: None)
    qtbot.addWidget(panel)

    assert panel.apply()
    assert not config_store.path.exists()


class TestInvalidToolOptions:
    @pytest.fixture
    def panel(
        self,
        qtbot: QtBot,
        config_store: ConfigStore,
        global_config: ConfigSection[GlobalConfig],
        tools: ToolManager,
    ) -> OptionsPanel:
        config_store.path.write_text("[tools.counter]\nstep = 99\n")
        config_store.load()

        def resolve(section: ConfigSection[Any]) -> None:
            section.resolve(Resolution.RESET_SECTION)

        panel = OptionsPanel(global_config, tools, resolve)
        qtbot.addWidget(panel)
        panel.refresh()
        return panel

    def test_tab_offers_to_resolve(self, panel: OptionsPanel) -> None:
        assert tab(panel, "Counter").findChild(QLineEdit) is None
        assert tab(panel, "Counter").findChild(QPushButton).text() == "Resolve..."

    def test_resolving_shows_the_form(
        self, panel: OptionsPanel, tools: ToolManager
    ) -> None:
        panel.tabs.setCurrentIndex(1)

        tab(panel, "Counter").findChild(QPushButton).click()

        assert tools.sections["counter"].is_valid
        assert tab(panel, "Counter").findChild(QLineEdit) is not None
        assert panel.tabs.currentIndex() == 1
