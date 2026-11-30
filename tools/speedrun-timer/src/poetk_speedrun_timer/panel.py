"""The widgets on the Speedrun Timer's panel."""

from collections.abc import Callable, Sequence
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from poetk import ZoneList
from poetk_speedrun_timer.run import AreaVisit, LevelReached, Run, RunEvent
from poetk_speedrun_timer.timer import TimerState

PANEL_WIDTH = 280
"""Wide enough for long zone names, so the panel doesn't change size."""

TIME_STYLE = "color: #e6e1d6; font-size: 26px; font-weight: bold;"
DIM_STYLE = "color: #a09a8c;"
AHEAD_STYLE = "color: #7fc97f;"
BEHIND_STYLE = "color: #e0736b;"

ICON_BUTTON_WIDTH = 30
ICON_SIZE = QSize(18, 18)
"""As large as the icons of the overlay's own buttons."""

_ICONS = Path(__file__).with_name("icons")

type EventRow = tuple[str, str, str, str]
"""An event as shown: when, what, how long it took, and the difference to the
compared run. The last two are empty where they don't apply."""


def format_time(seconds: float, *, tenths: bool = False) -> str:
    """Format ``seconds`` as ``m:ss``, or ``h:mm:ss`` from one hour on.

    With ``tenths``, a tenth of a second is added, as in ``m:ss.t``. The time
    is rounded down, like a stopwatch.
    """
    hours, rest = divmod(int(seconds), 3600)
    minutes, whole_seconds = divmod(rest, 60)
    text = f"{minutes}:{whole_seconds:02}"
    if hours:
        text = f"{hours}:{minutes:02}:{whole_seconds:02}"
    if tenths:
        text += f".{int(seconds * 10) % 10}"
    return text


def format_difference(seconds: float) -> str:
    """Format a difference to the compared run, e.g. ``-0:12`` when ahead.

    Less than a second shows as ``0:00``, without a sign: even.
    """
    text = format_time(abs(seconds))
    if int(abs(seconds)) == 0:
        return text
    return ("-" if seconds < 0 else "+") + text


def difference_style(text: str) -> str:
    """Green when ahead of the compared run, red when behind, else dim."""
    if text.startswith("-"):
        return AHEAD_STYLE
    if text.startswith("+"):
        return BEHIND_STYLE
    return DIM_STYLE


def area_name(visit: AreaVisit, zones: ZoneList) -> str:
    """The area's name as the game reported it, else from ``zones``, else its id."""
    return visit.name or zones.name(visit.area_id) or visit.area_id


def event_row(
    event: RunEvent,
    run: Run,
    zones: ZoneList,
    *,
    duration: float | None = None,
    difference: float | None = None,
) -> EventRow:
    """How ``event`` of ``run`` is shown.

    Args:
        event: The event to show.
        run: The run it belongs to.
        zones: Names areas the game didn't name.
        duration: How long the area visit took, if it is one.
        difference: How much later than the compared run it is, if compared.

    Level-ups and deaths name the character, unless the run's only character
    is theirs.
    """
    when = format_time(event.time)
    behind = "" if difference is None else format_difference(difference)
    if isinstance(event, AreaVisit):
        took = "" if duration is None else format_time(duration)
        return when, area_name(event, zones), took, behind
    what = f"Level {event.level}" if isinstance(event, LevelReached) else "Death"
    if run.characters != [event.character]:
        what += f" ({event.character})"
    return when, what, "", behind


class EventList(QWidget):
    """The latest events of the run, oldest at the top."""

    def __init__(self) -> None:
        """Create an empty list."""
        super().__init__()
        _fix_width(self)
        self._grid = QGridLayout()
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setColumnStretch(1, 1)
        self._rows: list[tuple[QLabel, QLabel, QLabel, QLabel]] = []
        self.message = QLabel()
        self.message.setStyleSheet(DIM_STYLE)
        self.message.setWordWrap(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(self._grid)
        layout.addWidget(self.message)

    def show_events(self, rows: Sequence[EventRow], message: str = "") -> None:
        """Show ``rows``, or ``message`` instead if there are none."""
        while len(self._rows) < len(rows):
            self._add_row()
        for labels, row in zip(self._rows, rows, strict=False):
            for label, text in zip(labels, row, strict=True):
                label.setText(text)
                label.setVisible(True)
            labels[3].setStyleSheet(difference_style(row[3]))
        for labels in self._rows[len(rows) :]:
            for label in labels:
                label.setVisible(False)
        self.message.setText(message)
        self.message.setVisible(not rows and bool(message))

    def rows(self) -> list[EventRow]:
        """The rows shown."""
        return [
            (when.text(), what.text(), took.text(), behind.text())
            for when, what, took, behind in self._rows
            if not when.isHidden()
        ]

    def _add_row(self) -> None:
        labels = (QLabel(), QLabel(), QLabel(), QLabel())
        when, _what, took, behind = labels
        when.setStyleSheet(DIM_STYLE)
        took.setAlignment(Qt.AlignmentFlag.AlignRight)
        behind.setAlignment(Qt.AlignmentFlag.AlignRight)
        row = len(self._rows)
        for column, label in enumerate(labels):
            self._grid.addWidget(label, row, column)
        self._rows.append(labels)


class TimerControls(QWidget):
    """Buttons to start, pause, finish, reset and save the run."""

    def __init__(
        self,
        on_toggle: Callable[[], None],
        on_finish: Callable[[], None],
        on_reset: Callable[[], None],
        on_save: Callable[[], None],
        has_unsaved_changes: Callable[[], bool],
    ) -> None:
        """Create the controls.

        Reset calls ``on_reset`` right away if the run is saved, else it asks
        first.
        """
        super().__init__()
        _fix_width(self)
        self._on_reset = on_reset
        self._has_unsaved_changes = has_unsaved_changes
        self.toggle = _icon_button("start.svg", "Start")
        self.finish = _icon_button("finish.svg", "Finish")
        self.reset = _icon_button("reset.svg", "Reset")
        self.save = _icon_button("save.svg", "Save run")
        self.confirm_reset = QPushButton("Discard run")
        self.cancel_reset = QPushButton("Keep it")
        self.status = QLabel()
        self.status.setStyleSheet(DIM_STYLE)
        self.status.setWordWrap(True)
        self.status.setVisible(False)

        buttons = QHBoxLayout()
        for button in (self.toggle, self.finish, self.reset, self.save):
            buttons.addWidget(button)
        buttons.addStretch()
        self._confirmation = QWidget()
        confirmation = QHBoxLayout(self._confirmation)
        confirmation.setContentsMargins(0, 0, 0, 0)
        confirmation.addWidget(self.confirm_reset)
        confirmation.addWidget(self.cancel_reset)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(buttons)
        layout.addWidget(self._confirmation)
        layout.addWidget(self.status)
        self._confirmation.setVisible(False)

        self.toggle.clicked.connect(lambda: on_toggle())
        self.finish.clicked.connect(lambda: on_finish())
        self.reset.clicked.connect(self._ask_to_reset)
        self.save.clicked.connect(lambda: on_save())
        self.confirm_reset.clicked.connect(self._reset)
        self.cancel_reset.clicked.connect(lambda: self._confirmation.setVisible(False))

    @property
    def asking(self) -> bool:
        """Whether Reset waits for the user to confirm."""
        return not self._confirmation.isHidden()

    def show_state(self, state: TimerState) -> None:
        """Enable the buttons that do something in ``state``."""
        running = state is TimerState.RUNNING
        icon, tooltip = ("pause.svg", "Pause") if running else ("start.svg", "Start")
        if state is TimerState.PAUSED:
            tooltip = "Resume"
        self.toggle.setIcon(QIcon(str(_ICONS / icon)))
        self.toggle.setToolTip(tooltip)
        self.toggle.setEnabled(state is not TimerState.FINISHED)
        self.finish.setEnabled(state in (TimerState.RUNNING, TimerState.PAUSED))
        self.reset.setEnabled(state is not TimerState.READY)
        self.save.setEnabled(state is not TimerState.READY)

    def show_status(self, text: str) -> None:
        """Tell the user how saving went, or hide the message if ``text`` is empty."""
        self.status.setText(text)
        self.status.setVisible(bool(text))

    def _ask_to_reset(self) -> None:
        if self._has_unsaved_changes():
            self._confirmation.setVisible(True)
        else:
            self._reset()

    def _reset(self) -> None:
        self._confirmation.setVisible(False)
        self._on_reset()


def _fix_width(widget: QWidget) -> None:
    widget.setFixedWidth(PANEL_WIDTH)
    # Stretch inside the widget would otherwise stretch the panel to the screen.
    widget.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Preferred)


def _icon_button(icon_file: str, tooltip: str) -> QPushButton:
    button = QPushButton(QIcon(str(_ICONS / icon_file)), "")
    button.setIconSize(ICON_SIZE)
    button.setToolTip(tooltip)
    button.setFixedWidth(ICON_BUTTON_WIDTH)
    return button
