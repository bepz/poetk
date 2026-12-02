"""The widgets on the Heatmap panel."""

from collections.abc import Set
from pathlib import Path

from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from poetk import theme
from poetk_heatmap.recording import Button, Recording
from poetk_heatmap.view import Part

PANEL_ICON = Path(__file__).with_name("icons") / "heatmap.svg"
"""Shown on the button of the minimized panel."""

CONTROLS_STYLE = "QPushButton:checked { background-color: rgba(200, 170, 110, 90); }"
"""A pressed look for the Show heatmap toggle."""

PART_LABELS = {
    Part.MOVEMENT: "Movement",
    Part.LEFT_CLICKS: "Left clicks",
    Part.RIGHT_CLICKS: "Right clicks",
}


def summary(recording: Recording) -> str:
    """What ``recording`` counted, in a few words."""
    return " · ".join(
        (
            _count(recording.moves, "move"),
            _count(recording.click_count(Button.LEFT), "left click"),
            _count(recording.click_count(Button.RIGHT), "right click"),
        )
    )


def _count(number: int, thing: str) -> str:
    return f"{number:,} {thing}" + ("" if number == 1 else "s")


class HeatmapControls(QWidget):
    """Shows or hides the heatmap and its parts, and resets the recording."""

    def __init__(self) -> None:
        """Create the controls. The tool connects their signals."""
        super().__init__()
        self.setStyleSheet(CONTROLS_STYLE)
        self.show_heatmap = QPushButton("Show heatmap")
        self.show_heatmap.setCheckable(True)
        self.parts = {part: QCheckBox(label) for part, label in PART_LABELS.items()}
        self.reset = QPushButton("Reset")

        self.reset_question = QLabel("Reset the heatmap? This can't be undone.")
        self.reset_question.setWordWrap(True)
        self.confirm_reset = QPushButton("Reset")
        self.cancel_reset = QPushButton("Keep it")
        self._resetting = QWidget()
        question = QVBoxLayout(self._resetting)
        question.setContentsMargins(0, 0, 0, 0)
        question.addWidget(self.reset_question)
        question.addLayout(_row(self.confirm_reset, self.cancel_reset))

        self.hotkey_problem = QLabel()
        self.hotkey_problem.setStyleSheet(theme.DIM_STYLE)
        self.hotkey_problem.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(_row(self.show_heatmap, self.reset))
        layout.addLayout(_row(*self.parts.values()))
        layout.addWidget(self._resetting)
        layout.addWidget(self.hotkey_problem)
        self.finish_resetting()
        self.show_hotkey_problem("")

    @property
    def chosen_parts(self) -> Set[Part]:
        """The parts of the heatmap that are ticked."""
        return frozenset(part for part, box in self.parts.items() if box.isChecked())

    def show_parts(self, parts: Set[Part]) -> None:
        """Tick the boxes of ``parts``, without reporting it."""
        for part, box in self.parts.items():
            box.blockSignals(True)
            box.setChecked(part in parts)
            box.blockSignals(False)

    @property
    def resetting(self) -> bool:
        """Whether Reset waits for the player to confirm."""
        return not self._resetting.isHidden()

    def start_resetting(self) -> None:
        """Ask whether to reset the recording."""
        self._resetting.setVisible(True)

    def finish_resetting(self) -> None:
        """Stop asking."""
        self._resetting.setVisible(False)

    def show_hotkey_problem(self, text: str) -> None:
        """Tell the player why the hotkey can't be used, or hide the message."""
        self.hotkey_problem.setText(text)
        self.hotkey_problem.setVisible(bool(text))


def _row(*widgets: QWidget) -> QHBoxLayout:
    row = QHBoxLayout()
    for widget in widgets:
        row.addWidget(widget)
    return row
