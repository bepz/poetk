from typing import Any

import pytest
from PySide6.QtWidgets import QCheckBox, QDoubleSpinBox, QLineEdit, QPushButton
from pytestqt.qtbot import QtBot

from poetk import Tool
from poetk.app.options_dialog import OptionsDialog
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
def dialog(
    qtbot: QtBot,
    global_config: ConfigSection[GlobalConfig],
    tools: ToolManager,
    resolved: list[ConfigSection[Any]],
) -> OptionsDialog:
    dialog = OptionsDialog(global_config, tools, resolved.append)
    qtbot.addWidget(dialog)
    dialog.refresh()
    return dialog


def tab_titles(dialog: OptionsDialog) -> list[str]:
    return [dialog.tabs.tabText(index) for index in range(dialog.tabs.count())]


def tab(dialog: OptionsDialog, title: str) -> Any:
    return dialog.tabs.widget(tab_titles(dialog).index(title))


def test_has_general_tab_and_one_tab_per_tool(dialog: OptionsDialog) -> None:
    assert tab_titles(dialog) == ["General", "Counter"]


def test_general_options_are_saved(
    dialog: OptionsDialog, global_config: ConfigSection[GlobalConfig]
) -> None:
    tab(dialog, "General").findChild(QDoubleSpinBox).setValue(0.5)

    assert dialog.apply()

    assert global_config.value.overlay_opacity == 0.5


def test_disabling_a_tool_is_saved(
    dialog: OptionsDialog, global_config: ConfigSection[GlobalConfig]
) -> None:
    tab(dialog, "Counter").findChild(QCheckBox).setChecked(False)

    dialog.apply()

    assert global_config.value.enabled_tools == {"counter": False}


def test_tool_options_are_saved(dialog: OptionsDialog, tools: ToolManager) -> None:
    tab(dialog, "Counter").findChild(QLineEdit).setText("Deaths")

    dialog.apply()

    assert tools.sections["counter"].value.label == "Deaths"


def test_unchanged_options_are_not_saved_again(
    dialog: OptionsDialog, config_store: ConfigStore
) -> None:
    dialog.apply()

    assert not config_store.path.exists()


def test_invalid_values_are_shown_and_nothing_is_saved(
    dialog: OptionsDialog, global_config: ConfigSection[GlobalConfig]
) -> None:
    tab(dialog, "General").findChild(QDoubleSpinBox).setValue(0.5)
    tab(dialog, "Counter").findChild(QLineEdit).setText("")

    assert not dialog.apply()

    assert "Counter > label: String should have at least 1 character" in (
        dialog.error_label.text()
    )
    assert global_config.value.overlay_opacity == 0.9


def test_ok_saves_and_closes(
    dialog: OptionsDialog, global_config: ConfigSection[GlobalConfig]
) -> None:
    dialog.show()
    tab(dialog, "General").findChild(QDoubleSpinBox).setValue(0.5)

    dialog.accept()

    assert not dialog.isVisible()
    assert global_config.value.overlay_opacity == 0.5


def test_ok_with_invalid_values_stays_open(dialog: OptionsDialog) -> None:
    dialog.show()
    tab(dialog, "Counter").findChild(QLineEdit).setText("")

    dialog.accept()

    assert dialog.isVisible()


def test_apply_before_refresh_saves_nothing(
    qtbot: QtBot,
    global_config: ConfigSection[GlobalConfig],
    tools: ToolManager,
    config_store: ConfigStore,
) -> None:
    dialog = OptionsDialog(global_config, tools, lambda _: None)
    qtbot.addWidget(dialog)

    assert dialog.apply()
    assert not config_store.path.exists()


class TestInvalidToolOptions:
    @pytest.fixture
    def dialog(
        self,
        qtbot: QtBot,
        config_store: ConfigStore,
        global_config: ConfigSection[GlobalConfig],
        tools: ToolManager,
    ) -> OptionsDialog:
        config_store.path.write_text("[tools.counter]\nstep = 99\n")
        config_store.load()

        def resolve(section: ConfigSection[Any]) -> None:
            section.resolve(Resolution.RESET_SECTION)

        dialog = OptionsDialog(global_config, tools, resolve)
        qtbot.addWidget(dialog)
        dialog.refresh()
        return dialog

    def test_tab_offers_to_resolve(self, dialog: OptionsDialog) -> None:
        assert tab(dialog, "Counter").findChild(QLineEdit) is None
        assert tab(dialog, "Counter").findChild(QPushButton).text() == "Resolve..."

    def test_resolving_shows_the_form(
        self, dialog: OptionsDialog, tools: ToolManager
    ) -> None:
        dialog.tabs.setCurrentIndex(1)

        tab(dialog, "Counter").findChild(QPushButton).click()

        assert tools.sections["counter"].is_valid
        assert tab(dialog, "Counter").findChild(QLineEdit) is not None
        assert dialog.tabs.currentIndex() == 1
