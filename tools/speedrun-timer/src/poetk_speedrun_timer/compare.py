"""Comparing a run with another, zone by zone.

A run's split for a zone is the run time at which it first entered it.
Comparing two runs gives, for every zone both entered, how much later the
run entered it than the other: negative when it was faster.
"""

from poetk_speedrun_timer.run import AreaVisit, Run


def splits(run: Run) -> dict[str, float]:
    """The run time at which ``run`` first entered each area."""
    first_entries: dict[str, float] = {}
    for event in run.events:
        if isinstance(event, AreaVisit):
            first_entries.setdefault(event.area_id, event.time)
    return first_entries


def differences(run: Run, compared: Run) -> dict[int, float]:
    """How much later ``run`` first entered each area than ``compared`` did.

    Returns:
        The differences by the index of the visit in ``run.events``, in the
        order of the run. Areas ``compared`` never entered have none.
    """
    theirs = splits(compared)
    entered: set[str] = set()
    result: dict[int, float] = {}
    for index, event in enumerate(run.events):
        if not isinstance(event, AreaVisit) or event.area_id in entered:
            continue
        entered.add(event.area_id)
        if event.area_id in theirs:
            result[index] = event.time - theirs[event.area_id]
    return result
