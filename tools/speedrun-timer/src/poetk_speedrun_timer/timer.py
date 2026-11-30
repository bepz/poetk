"""The timer: its states, its clock, and the events of the run it times.

The timer doesn't read a clock itself. Every method that needs the time takes
``now``, a monotonic time in seconds such as `time.monotonic`, so the run
time doesn't depend on the client log's one-second timestamps.
"""

from datetime import datetime
from enum import Enum
from pathlib import Path

from pydantic import BaseModel, ValidationError

from poetk_speedrun_timer.run import AreaVisit, Death, LevelReached, Run, RunEvent


class TimerState(Enum):
    """What the timer is doing."""

    READY = "ready"
    RUNNING = "running"
    PAUSED = "paused"
    FINISHED = "finished"


class SavedTimer(BaseModel):
    """What the timer remembers between sessions."""

    state: TimerState = TimerState.READY
    run: Run | None = None
    saved_to: Path | None = None


class Timer:
    """Times a run and records its events.

    Events only count while the timer runs.
    """

    def __init__(self, saved: SavedTimer | None = None) -> None:
        """Create a timer, ready to start, or continue a ``saved`` one.

        A run that was running when it was saved continues paused: the time
        in between is unknown.
        """
        saved = saved or SavedTimer()
        self.run = saved.run
        self.saved_to = saved.saved_to
        """The file the run was last saved to, if any."""
        self.state = saved.state
        if self.run is None:
            self.state = TimerState.READY
        elif self.state is TimerState.RUNNING:
            self.state = TimerState.PAUSED
        self._resumed_at: float | None = None
        self._unnamed_visit: AreaVisit | None = None

    def save(self, now: float) -> SavedTimer:
        """The timer's state as of ``now``, to continue it later."""
        return SavedTimer(
            state=self.state, run=self.snapshot(now), saved_to=self.saved_to
        )

    def snapshot(self, now: float) -> Run | None:
        """A copy of the run as of ``now``, e.g. to save it."""
        if self.run is None:
            return None
        return self.run.model_copy(update={"time": self.elapsed(now)}, deep=True)

    def elapsed(self, now: float) -> float:
        """The run time at ``now``: the time spent running."""
        if self.run is None:
            return 0.0
        if self._resumed_at is None:
            return self.run.time
        return self.run.time + now - self._resumed_at

    def toggle(self, now: float, started_at: datetime) -> None:
        """Start, pause or resume the run, depending on the state.

        Args:
            now: The monotonic time.
            started_at: The wall-clock time, kept as the run's start.
        """
        if self.state is TimerState.READY:
            self.run = Run(started_at=started_at)
            self._resume(now)
        elif self.state is TimerState.RUNNING:
            self._pause(now)
            self.state = TimerState.PAUSED
        elif self.state is TimerState.PAUSED:
            self._resume(now)
        # A finished run stays as it is.

    def finish(self, now: float) -> None:
        """End the run for good. Only Reset changes a finished run."""
        if self.run is None or self.state is TimerState.FINISHED:
            return
        if self.state is TimerState.RUNNING:
            self._pause(now)
        self._end_visit(self.run.time)
        self._finish()

    def reset(self) -> None:
        """Discard the run and get ready for the next."""
        self.run = None
        self.saved_to = None
        self.state = TimerState.READY
        self._resumed_at = None
        self._unnamed_visit = None

    def duration(self, event: RunEvent, now: float) -> float | None:
        """How long the area visit ``event`` took, or has taken so far.

        `None` for other events, and for the visit that finished the run.
        """
        if not isinstance(event, AreaVisit):
            return None
        if event.duration is not None:
            return event.duration
        if self.run is not None and event is self.run.current_visit():
            return self.elapsed(now) - event.time
        return None

    def enter_area(
        self,
        now: float,
        area_id: str,
        logged_at: datetime,
        *,
        start_zone: str | None = None,
        finish_zone: str | None = None,
    ) -> None:
        """Record that the player entered the area ``area_id``.

        Args:
            now: The monotonic time.
            area_id: The area's id, e.g. ``G1_1``.
            logged_at: When the game logged it.
            start_zone: Entering this area starts a timer that is ready.
            finish_zone: Entering this area finishes a running run.
        """
        self._unnamed_visit = None
        if self.state is TimerState.READY and area_id == start_zone:
            self.toggle(now, logged_at)
        if self.run is None or self.state is not TimerState.RUNNING:
            return
        time = self.elapsed(now)
        self._end_visit(time)
        visit = AreaVisit(time=time, logged_at=logged_at, area_id=area_id)
        self.run.events.append(visit)
        self._unnamed_visit = visit
        if area_id == finish_zone:
            self._pause(now)
            self._finish()

    def name_area(self, name: str) -> None:
        """Name the area just entered, once the game reports its name."""
        if self._unnamed_visit is not None:
            self._unnamed_visit.name = name
            self._unnamed_visit = None

    def level_up(
        self, now: float, character: str, level: int, logged_at: datetime
    ) -> None:
        """Record that ``character`` reached ``level``."""
        if self.run is None or self.state is not TimerState.RUNNING:
            return
        self.run.events.append(
            LevelReached(
                time=self.elapsed(now),
                logged_at=logged_at,
                character=character,
                level=level,
            )
        )
        if character not in self.run.characters:
            self.run.characters.append(character)

    def die(self, now: float, character: str, logged_at: datetime) -> None:
        """Record that ``character`` died."""
        if self.run is None or self.state is not TimerState.RUNNING:
            return
        self.run.events.append(
            Death(time=self.elapsed(now), logged_at=logged_at, character=character)
        )

    def _resume(self, now: float) -> None:
        self._resumed_at = now
        self.state = TimerState.RUNNING

    def _pause(self, now: float) -> None:
        assert self.run is not None  # Only a run can be running.
        self.run.time = self.elapsed(now)
        self._resumed_at = None

    def _end_visit(self, time: float) -> None:
        assert self.run is not None  # Only a run has visits.
        if visit := self.run.current_visit():
            visit.duration = time - visit.time

    def _finish(self) -> None:
        assert self.run is not None  # Only a run can finish.
        self.run.finished = True
        self.state = TimerState.FINISHED


def load_timer(path: Path) -> Timer:
    """Continue the timer saved at ``path``, or start fresh if there is none."""
    try:
        saved = SavedTimer.model_validate_json(path.read_text(encoding="utf-8"))
    except OSError, ValidationError:
        saved = SavedTimer()
    return Timer(saved)


def save_timer(timer: Timer, now: float, path: Path) -> None:
    """Write the state of ``timer`` as of ``now`` to ``path``."""
    path.write_text(timer.save(now).model_dump_json(indent=2) + "\n", encoding="utf-8")
