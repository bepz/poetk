from collections.abc import Callable

import pytest
from pydantic import BaseModel, Field
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication, QPushButton
from pytestqt.qtbot import QtBot

from poetk.app.invalid_config import InvalidConfigDialog, ask_resolution
from poetk.config import ConfigSection, ConfigStore, Resolution


class VolumeConfig(BaseModel):
    volume: int = Field(default=50, le=100)


@pytest.fixture
def section(config_store: ConfigStore) -> ConfigSection[VolumeConfig]:
    config_store.path.write_text("[tools.sound]\nvolume = 500\n")
    section = config_store.register("tools.sound", VolumeConfig)
    config_store.load()
    return section


def test_lists_invalid_values(
    qtbot: QtBot, section: ConfigSection[VolumeConfig]
) -> None:
    dialog = InvalidConfigDialog("Sound", section)

    assert "Sound" in dialog.text()
    assert (
        "volume: Input should be less than or equal to 100" in dialog.informativeText()
    )


@pytest.mark.parametrize(
    ("button", "resolution"),
    [
        (lambda dialog: dialog.keep_valid_button, Resolution.KEEP_VALID),
        (lambda dialog: dialog.reset_button, Resolution.RESET_SECTION),
        (lambda dialog: dialog.leave_button, Resolution.LEAVE),
    ],
)
def test_clicked_button_decides_resolution(
    qtbot: QtBot,
    section: ConfigSection[VolumeConfig],
    button: Callable[[InvalidConfigDialog], QPushButton],
    resolution: Resolution,
) -> None:
    dialog = InvalidConfigDialog("Sound", section)

    button(dialog).click()

    assert dialog.resolution() is resolution


def test_closing_without_choice_leaves_section(
    qtbot: QtBot, section: ConfigSection[VolumeConfig]
) -> None:
    assert InvalidConfigDialog("Sound", section).resolution() is Resolution.LEAVE


def test_ask_resolution_waits_for_choice(
    qtbot: QtBot, section: ConfigSection[VolumeConfig]
) -> None:
    def click_reset() -> None:
        dialog = QApplication.activeModalWidget()
        assert isinstance(dialog, InvalidConfigDialog)
        dialog.reset_button.click()

    QTimer.singleShot(0, click_reset)

    assert ask_resolution("Sound", section) is Resolution.RESET_SECTION
